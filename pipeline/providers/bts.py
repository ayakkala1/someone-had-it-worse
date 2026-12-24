"""US Bureau of Transportation Statistics, Marketing Carrier On-Time Performance.

The marketing-carrier table is used in preference to the reporting-carrier one
because it carries the flight number printed on the passenger's ticket, and it
includes regional flights sold under a larger airline's code.

Monthly files, free, no key, published roughly six weeks after month end.
"""
from __future__ import annotations

import io
import os
import zipfile
from pathlib import Path

import pandas as pd
import requests

from ..schema import conform
from .base import Coverage, FlightProvider, ProviderUnavailable

URL = ("https://transtats.bts.gov/PREZIP/On_Time_Marketing_Carrier_On_Time_Performance_"
       "Beginning_January_2018_{y}_{m}.zip")

USE = ["FlightDate", "Marketing_Airline_Network", "Flight_Number_Marketing_Airline",
       "Operating_Airline ", "Tail_Number", "Origin", "OriginCityName", "Dest", "DestCityName",
       "CRSDepTime", "DepDelay", "TaxiOut", "TaxiIn", "CRSArrTime", "ArrDelay", "Cancelled",
       "CancellationCode", "Diverted", "CRSElapsedTime", "ActualElapsedTime", "AirTime",
       "Distance", "CarrierDelay", "WeatherDelay", "NASDelay", "SecurityDelay",
       "LateAircraftDelay", "FirstDepTime", "TotalAddGTime", "LongestAddGTime",
       "DivAirportLandings", "DivReachedDest", "DivArrDelay",
       "Div1Airport", "Div1TotalGTime", "Div1WheelsOn", "Div1WheelsOff", "Div2Airport", "Div2TotalGTime",
       "Div3Airport", "Div3TotalGTime", "Div4Airport", "Div5Airport", "Duplicate"]

ACROSS_DATE_LINE = {"GUM", "SPN"}


def hhmm(s: pd.Series) -> pd.Series:
    v = pd.to_numeric(s, errors="coerce")
    return (v // 100) * 60 + v % 100


def normalise(raw: pd.DataFrame) -> pd.DataFrame:
    r = raw.rename(columns=lambda c: c.strip())
    if "Duplicate" in r:
        r = r[r["Duplicate"].fillna("N") != "Y"]
    n = lambda c: pd.to_numeric(r[c], errors="coerce")  # noqa: E731
    sched_dep, elapsed = hhmm(r["CRSDepTime"]), n("CRSElapsedTime")
    # Scheduled duration plus both local clocks gives the timezone difference
    # between the airports, so arrival dates need no timezone database.
    tz = (hhmm(r["CRSArrTime"]) - sched_dep - elapsed + 720) % 1440 - 720
    tz = tz.mask(r["Origin"].isin(ACROSS_DATE_LINE) & ~r["Dest"].isin(ACROSS_DATE_LINE) & (tz > 0), tz - 1440)
    tz = tz.mask(r["Dest"].isin(ACROSS_DATE_LINE) & ~r["Origin"].isin(ACROSS_DATE_LINE) & (tz < 0), tz + 1440)
    sched_arr = sched_dep + elapsed + tz

    diverted, reached = n("Diverted") == 1, n("DivReachedDest") == 1
    arr_delay = n("ArrDelay").where(~(diverted & reached), n("DivArrDelay"))
    dep = sched_dep + n("DepDelay")
    arr = sched_arr + arr_delay
    first = hhmm(r["FirstDepTime"])
    # FirstDepTime is a bare clock. It precedes the final gate departure, so
    # place it on the last day that satisfies that; for cancelled flights with
    # no final departure, the first occurrence not hours before schedule.
    anchor = dep.where(dep.notna(), sched_dep + 1440 - 60)
    first = first + ((anchor - first) // 1440) * 1440

    div_airports = pd.Series("", index=r.index)
    if diverted.any():   # row-wise join is slow, so only touch the few diverted rows
        divs = r.loc[diverted, [f"Div{i}Airport" for i in range(1, 6)]].fillna("").astype(str)
        div_airports.loc[diverted] = [",".join(v for v in row if v) for row in divs.to_numpy()]
    # BTS occasionally reports more time away from the gate than elapsed between
    # the first and final departures. Fall back to the longest single stint if
    # that fits, otherwise treat the measurement as missing.
    total, longest = n("TotalAddGTime"), n("LongestAddGTime")
    window = dep - first
    bad = (n("Cancelled") != 1) & (total > window)
    total = total.where(~bad, longest)
    total = total.where(~((n("Cancelled") != 1) & (total > window)))
    longest = longest.where(longest <= total)

    out = pd.DataFrame({
        "date": r["FlightDate"].astype(str).str[:10],
        "airline": r["Marketing_Airline_Network"], "operator": r["Operating_Airline"],
        "flight": n("Flight_Number_Marketing_Airline"), "tail": r["Tail_Number"],
        "origin": r["Origin"], "dest": r["Dest"],
        "origin_city": r["OriginCityName"], "dest_city": r["DestCityName"],
        "sched_dep": sched_dep, "dep": dep, "wheels_off": dep + n("TaxiOut"),
        "arr": arr, "wheels_on": arr - n("TaxiIn"), "sched_arr": sched_arr, "first_dep": first,
        "dep_delay": n("DepDelay"), "arr_delay": arr_delay,
        "taxi_out": n("TaxiOut"), "taxi_in": n("TaxiIn"), "air": n("AirTime"),
        "sched_elapsed": elapsed, "distance": n("Distance"),
        "gate_return_min": total, "gate_return_longest": longest,
        "cancelled": n("Cancelled") == 1, "cancel_code": r["CancellationCode"],
        "diverted": diverted, "div_reached": diverted & reached,
        "div_landings": n("DivAirportLandings"),
        "div_ground": r[["Div1TotalGTime", "Div2TotalGTime", "Div3TotalGTime"]]
            .apply(pd.to_numeric, errors="coerce").sum(axis=1, min_count=1),
        "div_airports": div_airports,
        "div_on": hhmm(r["Div1WheelsOn"]), "div_off": hhmm(r["Div1WheelsOff"]),
        "cause_carrier": n("CarrierDelay"), "cause_weather": n("WeatherDelay"),
        "cause_nas": n("NASDelay"), "cause_security": n("SecurityDelay"),
        "cause_late_aircraft": n("LateAircraftDelay"),
    })
    out = out[out["flight"].notna()]
    return conform(out)


class BTSProvider(FlightProvider):
    name = "bts"

    def __init__(self, cache: str | Path = ".cache/bts"):
        self.cache = Path(cache)
        self._month: tuple[str, pd.DataFrame] | None = None

    def coverage(self) -> Coverage:
        return Coverage(
            source="US Bureau of Transportation Statistics, Marketing Carrier On-Time Performance",
            source_url="https://www.transtats.bts.gov/",
            kind="historical",
            population="Scheduled domestic passenger flights reported to the US Department of "
                       "Transportation by the marketing carriers required to file. International "
                       "flights, charters, cargo and non-reporting airlines are not included.",
            unobserved=["boarding times", "departure estimate revisions", "announcements"])

    @staticmethod
    def published(year: int, month: int) -> bool:
        r = requests.head(URL.format(y=year, m=month), allow_redirects=True, timeout=60)
        return r.status_code == 200 and int(r.headers.get("Content-Length", 0)) > 1_000_000

    def _zip(self, year: int, month: int) -> Path:
        path = self.cache / f"mkt_{year}_{month}.zip"
        if path.exists():
            return path
        self.cache.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f".{os.getpid()}.part")     # never shared between workers
        with requests.get(URL.format(y=year, m=month), stream=True, timeout=120) as r:
            if r.status_code != 200 or int(r.headers.get("Content-Length", 0)) < 1_000_000:
                raise ProviderUnavailable(f"BTS has not published {year}-{month:02d}")
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        with zipfile.ZipFile(tmp) as z:     # refuse a truncated download
            if z.testzip():
                raise ProviderUnavailable(f"Corrupt BTS archive for {year}-{month:02d}")
        os.replace(tmp, path)
        return path

    def month(self, year: int, month: int) -> pd.DataFrame:
        key = f"{year}-{month:02d}"
        if self._month and self._month[0] == key:
            return self._month[1]
        parsed = self.cache / f"norm_{key}.pkl"
        source = self._zip(year, month)
        if parsed.exists() and parsed.stat().st_mtime > max(source.stat().st_mtime,
                                                            Path(__file__).stat().st_mtime):
            df = pd.read_pickle(parsed)
        else:
            with zipfile.ZipFile(source) as z:
                name = next(n for n in z.namelist() if n.lower().endswith(".csv"))
                with z.open(name) as f:
                    raw = pd.read_csv(io.BufferedReader(f), usecols=lambda c: c.strip() in
                                      {u.strip() for u in USE}, dtype=str, encoding="latin-1")
            df = normalise(raw)
            tmp = parsed.with_suffix(f".{os.getpid()}.part")
            df.to_pickle(tmp)
            os.replace(tmp, parsed)     # another worker may be reading it
        self._month = (key, df)
        return df

    def flights(self, date: str) -> pd.DataFrame:
        y, m, _ = (int(x) for x in date.split("-"))
        df = self.month(y, m)
        day = df[df["date"] == date]
        if day.empty:
            raise ProviderUnavailable(f"No BTS flights for {date}")
        return day.reset_index(drop=True)

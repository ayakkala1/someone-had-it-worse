"""FlightAware AeroAPI: optional, partial, off by default.

Off unless AEROAPI_KEY is set *and* AEROAPI_LICENSE_CONFIRMED=yes, because the
Personal tier limits derivative works to personal and academic purposes.
At $0.005 per 15 records the $5 monthly allowance buys roughly 500 flights a
day: one airport, not a nation. Reports say so.
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from ..schema import conform
from .base import Coverage, FlightProvider, ProviderUnavailable

BASE = "https://aeroapi.flightaware.com/aeroapi"


def _ts(v):
    return datetime.fromisoformat(v.replace("Z", "+00:00")) if v else None


def normalise(flights: list[dict], date: str) -> pd.DataFrame:
    midnight = datetime.fromisoformat(date)
    rows = []
    for f in flights:
        o, d = f.get("origin") or {}, f.get("destination") or {}
        if not (o.get("code_iata") and d.get("code_iata") and f.get("operator_iata") and f.get("scheduled_out")):
            continue
        if not str(f.get("flight_number") or "").isdigit():
            continue

        def local(field, place):
            t = _ts(f.get(field))
            if not t or not place.get("timezone"): return None
            wall = t.astimezone(ZoneInfo(place["timezone"])).replace(tzinfo=None)
            return round((wall - midnight).total_seconds() / 60)

        def gap(a, b):
            x, y = _ts(f.get(a)), _ts(f.get(b))
            return round((y - x).total_seconds() / 60) if x and y else None

        sched = local("scheduled_out", o)
        if sched is None or not 0 <= sched < 1440:
            continue
        rows.append(dict(
            date=date, airline=f["operator_iata"], operator=f["operator_iata"], flight=int(f["flight_number"]),
            tail=f.get("registration"), origin=o["code_iata"], dest=d["code_iata"],
            origin_city=o.get("city"), dest_city=d.get("city"), sched_dep=sched,
            dep=local("actual_out", o), wheels_off=local("actual_off", o), wheels_on=local("actual_on", d),
            arr=local("actual_in", d), sched_arr=local("scheduled_in", d),
            dep_delay=gap("scheduled_out", "actual_out"), arr_delay=gap("scheduled_in", "actual_in"),
            taxi_out=gap("actual_out", "actual_off"), taxi_in=gap("actual_on", "actual_in"),
            air=gap("actual_off", "actual_on"), sched_elapsed=gap("scheduled_out", "scheduled_in"),
            distance=f.get("route_distance"), cancelled=bool(f.get("cancelled")),
            # The diverted flag alone does not say where it landed or whether it
            # continued, so such flights stay unranked (scoring.rankable).
            diverted=bool(f.get("diverted"))))
    return conform(pd.DataFrame(rows)) if rows else conform(pd.DataFrame())


class AeroAPIProvider(FlightProvider):
    name = "aeroapi"

    def __init__(self, airports=None, max_result_sets=None, session=None):
        self.key = os.environ.get("AEROAPI_KEY")
        if not self.key or os.environ.get("AEROAPI_LICENSE_CONFIRMED") != "yes":
            raise ProviderUnavailable("AeroAPI is off: set AEROAPI_KEY and AEROAPI_LICENSE_CONFIRMED=yes")
        self.airports = airports or os.environ.get("AEROAPI_AIRPORTS", "KSEA").split(",")
        self.budget = int(max_result_sets or os.environ.get("AEROAPI_MAX_RESULT_SETS", "30"))
        self.http = session or requests.Session()
        self.truncated = False

    def coverage(self) -> Coverage:
        where = ", ".join(self.airports)
        return Coverage(source="FlightAware AeroAPI", source_url="https://www.flightaware.com/commercial/aeroapi/",
                        kind="completed",
                        population=f"Partial coverage: departures from {where} only"
                                   + (", cut short by the request budget." if self.truncated else "."),
                        unobserved=["gate returns", "boarding times", "diversion airports", "delay causes"])

    def flights(self, date: str) -> pd.DataFrame:
        start = datetime.fromisoformat(date)
        # US local days span UTC+0 .. UTC+36h; filtered to the local date afterwards.
        window = {"start": start.strftime("%Y-%m-%dT00:00:00Z"),
                  "end": (start + timedelta(hours=36)).strftime("%Y-%m-%dT%H:00:00Z"), "max_pages": 1, "type": "Airline"}
        got: list[dict] = []
        for ap in self.airports:
            url, params = f"{BASE}/airports/{ap}/flights/departures", window
            while url:
                if self.budget <= 0:
                    self.truncated = True
                    break
                r = self.http.get(url, params=params, headers={"x-apikey": self.key}, timeout=60)
                self.budget -= 1
                if r.status_code == 429:
                    time.sleep(60); continue
                r.raise_for_status()
                body = r.json()
                got += body.get("departures", [])
                nxt = (body.get("links") or {}).get("next")
                url, params = (BASE + nxt if nxt else None), None
                time.sleep(6.1)     # Personal tier: 10 result sets a minute
        df = normalise(got, date)
        if df.empty:
            raise ProviderUnavailable(f"AeroAPI returned nothing for {date}")
        return df

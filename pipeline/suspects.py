"""The likeliest unluckiest flights on days BTS has not published, from aircraft tracks.

An estimate, never a report. Tracks have no schedules, so "late" here means later than
the same flight number on the same route usually was in the days around it. That misses
cancellations, flights that waited and never left, and returns to the gate, and it can
mistake a new timetable for a delay. So this names a few candidates a day, not a winner.

Like diversions.py it states facts and makes no jokes, because nobody has checked why a
flight went wrong. Flights that may have been accidents are left out: see `hold`.
"""
from __future__ import annotations

import json
import math
import re
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .accidents import QUIET, QUIET_AFTER_TROUBLE
from .diversions import FLOWN, ONWARD, RETURN, STOP, UNSEEN, Clock, join, shift
from .providers.adsblol import AIRLINES, CALLSIGN, HOURLY, PAGE
from .providers.weather import Weather
from .reference.tails import tail
from .schema import conform
from .scoring.engine import score

EPOCH = "2026-01-01"    # any fixed day; clocks below are local minutes since it began
WINDOW = 7              # days either side whose flights say when this one usually runs
SEEN = 4                # of those days, at least this many
STEADY = 75             # minutes between the quartiles of its usual takeoff; more, and "usual" means little
USUAL = 0.35            # a little before the median, because a flight that is often late hides its schedule
EARLY = 120             # minutes before usual that still count as today's flight
ODD = 180               # minutes from tomorrow's usual time that make a flight unlikely to be tomorrow's
SMALL_HOURS = 180       # a takeoff before 3 am belongs to the evening before
AGAIN = 60              # minutes: this near its time on another day, it is a timetable and not a delay
NEARBY = 100            # km: diverted this close, passengers go by road, and the aircraft's next hop is not theirs
TAXI = (15, 7)          # typical minutes from gate to takeoff, and from landing to gate
LISTED = 5
CARGO = 7000            # no airline here sells passenger tickets on numbers this high


# A late flight that would share the sky with the next day's gets another callsign. American's
# letter stands for the thousands, so AAL180Q is 1180; United and Delta add a letter to the
# number. This held for all but two of 159 such flights in the October 2026 records.
LETTERED = re.compile(r"^(AAL|UAL|DAL)(\d{1,4})([A-Z])$")
THOUSANDS = {"P": 0, "Q": 1000, "R": 2000, "G": 3000}


def plain(cs: str) -> str:
    """The callsign with the flight number as sold, where it can be told."""
    m = LETTERED.match(cs)
    if not m:
        return cs
    if m[1] == "AAL":
        return f"AAL{THOUSANDS[m[3]] + int(m[2])}" if m[3] in THOUSANDS and len(m[2]) < 4 else cs
    return f"{m[1]}{int(m[2])}"


def _minutes(clock: Clock, t: float, code: str) -> int | None:
    return clock.minute(t, code, EPOCH)


def apart(airports: dict, a: str, b: str) -> float:
    """Kilometres, near enough at this scale."""
    (la, lo), (lb, mo) = airports[a][:2], airports[b][:2]
    return math.hypot((lo - mo) * 111.2 * math.cos(math.radians(la)), (la - lb) * 111.2)


def trips(planes: dict[str, list[dict]], clock: Clock, airports: dict) -> list[dict]:
    """Journeys from where a flight number started to where it finally got its passengers."""
    goes = defaultdict(lambda: defaultdict(set))
    planes = {k: [{**x, "cs": plain(x["cs"]), "lettered": x["cs"][:3] in ("AAL", "DAL") and x["cs"][-1].isalpha()} for x in mine] for k, mine in planes.items()}
    for mine in planes.values():
        for x in mine:
            if x["o"] and x["d"] and x["o"] != x["d"] and CALLSIGN.match(x["cs"]):
                off = _minutes(clock, x["off"], x["o"])
                if off is not None:
                    goes[x["cs"], x["o"]][x["d"]].add(off // 1440)
    out = []
    for plane, mine in planes.items():
        for i, x in enumerate(mine):
            m = CALLSIGN.match(x["cs"])
            if not (m and x["o"] and x["d"]) or int(m[2]) >= CARGO or x["on"] - x["off"] < FLOWN:
                continue
            usual = goes[x["cs"], x["o"]]
            t = {"cs": x["cs"], "o": x["o"], "d": x["d"], "at": None, "ground": None, "plane": plane, "end": i,
                 "lettered": x["lettered"], "start": x["off"], "stop": x["on"], "alarm": x["alarm"],
                 "off": _minutes(clock, x["off"], x["o"]), "on": _minutes(clock, x["on"], x["d"])}
            if t["off"] is None or t["on"] is None:
                continue
            back = x["d"] == x["o"]
            sure = x["gap"] < UNSEEN and (not back or x["on"] - x["off"] >= RETURN[0] and x["top"] >= RETURN[1])
            # Landing somewhere it goes on one day only, then on to somewhere it often goes: a diversion.
            nxt = mine[i + 1] if i + 1 < len(mine) else None
            if sure and (back or len(usual[x["d"]]) <= 1) and nxt and nxt["o"] == x["d"] and nxt["d"] and nxt["d"] != x["o"] \
                    and len(usual.get(nxt["d"], ())) >= SEEN and STOP <= nxt["off"] - x["on"] < ONWARD \
                    and (nxt["cs"] == x["cs"] or not back and len(goes[nxt["cs"], nxt["o"]][nxt["d"]]) <= 1):
                if apart(airports, x["d"], nxt["d"]) < NEARBY:
                    continue
                out.append({**t, "d": nxt["d"], "at": x["d"], "ground": round((nxt["off"] - x["on"]) / 60), "end": i + 1,
                            "stop": nxt["on"], "on": _minutes(clock, nxt["on"], nxt["d"]), "alarm": x["alarm"] or nxt["alarm"]})
            else:
                out.append({**t, "back": back, "sure": sure})
    return [t for t in out if t["on"] is not None]


def _day(t: dict) -> int:
    return (t["off"] - SMALL_HOURS) // 1440


def usual(flown: list[dict], day: int) -> tuple[float, float, float] | None:
    """Usual takeoff and landing in minutes after midnight, and minutes in the air."""
    days = defaultdict(list)
    for t in flown:
        if t["at"] is None and 0 < abs(_day(t) - day) <= WINDOW:
            days[_day(t)].append(t)
    once = [v[0] for v in days.values() if len(v) == 1]
    if len(once) < SEEN:
        return None
    offs = sorted(t["off"] - _day(t) * 1440 for t in once)
    q = statistics.quantiles(offs, n=4, method="inclusive")
    if q[2] - q[0] > STEADY:
        return None
    off = offs[round(USUAL * (len(offs) - 1))]
    span = statistics.median(t["on"] - t["off"] for t in once)      # local clocks, so this holds the time difference
    return off, off + span, statistics.median(t["stop"] - t["start"] for t in once) / 60


def pick(flown: list[dict], backs: list[dict], day: int, off: float) -> dict | None:
    """The journey that was this day's flight, however late it ran."""
    late = lambda t: t["off"] - day * 1440 - off  # noqa: E731
    today = [t for t in flown if _day(t) == day and late(t) >= -EARLY]
    if today:
        return today[0]
    # Nothing left that day, so look among tomorrow's.
    after = [t for t in flown if _day(t) == day + 1]
    odd = [t for t in after if abs(late(t) - 1440) > ODD]
    if marked := [t for t in odd if t["lettered"]]:
        return marked[0]        # given another callsign to tell it from tomorrow's own
    if any(_day(b) == day and late(b) >= -EARLY for b in backs):
        return odd[0] if odd else None      # ours came back, and tried again
    # If two left, one is ours: the one less like tomorrow's own. Unless either went astray, when both may be tomorrow's.
    if len(after) < 2 or any(t["at"] for t in after) or any(_day(b) == day + 1 for b in backs):
        return None
    return max(after, key=lambda t: abs(late(t) - 1440))


def estimate(found: list[dict], date: str, typical_taxi: dict | None = None) -> pd.DataFrame:
    """Every flight that can be compared with its usual times, highest estimated index first."""
    day = (pd.Timestamp(date) - pd.Timestamp(EPOCH)).days
    routes, backs = defaultdict(list), defaultdict(list)
    for t in sorted(found, key=lambda t: t["start"]):
        if t.get("back"):
            backs[t["cs"], t["o"]].append(t)
        else:
            routes[t["cs"], t["o"], t["d"]].append(t)
    rows = []
    for (cs, o, d), flown in routes.items():
        if not any(day <= _day(t) <= day + 1 for t in flown) or not (u := usual(flown, day)):
            continue
        t = pick(flown, backs[cs, o], day, u[0])
        if not t:
            continue
        near = {_day(x) for x in flown if x is not t and 0 < abs(_day(x) - day) <= WINDOW
                and abs((x["off"] - t["off"] + 720) % 1440 - 720) <= AGAIN}
        late = t["on"] - day * 1440 - u[1]
        # It came back, and another aircraft (or the same one, under a new number) took over.
        first = next((b for b in backs[cs, o] if b["stop"] < t["start"] and t["start"] - b["stop"] < ONWARD
                      and b["off"] >= day * 1440 + u[0] - EARLY), None) if t["at"] is None else None
        # A brief or low return may be a glitch, so it is not reported, but it still counts against safety.
        back_sure = first is not None and first["sure"]
        rows.append({**t, "late": late, "usual_off": u[0], "usual_on": u[1], "air": u[2], "moved": bool(near) and late >= AGAIN and t["at"] is None,
                     "first": first, "at": t["at"] or (o if back_sure else None),
                     "ground": t["ground"] if t["ground"] is not None else round((t["start"] - first["stop"]) / 60) if back_sure else None})
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    div = df["at"].notna()
    arr = df["usual_on"] + TAXI[1]
    df["est"] = score(conform(pd.DataFrame({
        "origin": df["o"], "dest": df["d"], "cancelled": False, "diverted": div, "div_reached": div,
        "div_airports": df["at"].fillna(""), "div_ground": df["ground"].where(df["first"].isna()),
        "arr_delay": df["late"], "sched_elapsed": df["air"] + sum(TAXI), "sched_arr": arr, "arr": arr + df["late"]})),
        typical_taxi)[0]
    return df.sort_values(["est", "cs"], ascending=[False, True]).reset_index(drop=True)


def airlines(flown: pd.DataFrame) -> dict[tuple[str, int], str]:
    """(operator, number) -> the airline on the ticket, from the newest official month. Number 0 is for
    any number not seen that month, where the operator flies for one airline only."""
    one = flown.groupby(["operator", "flight"])["airline"].agg(["nunique", "first"])
    all_ = flown.groupby("operator")["airline"].agg(["nunique", "first"])
    return {(op, int(n)): a for (op, n), a in one.loc[one["nunique"] == 1, "first"].items()} \
        | {(op, 0): a for op, a in all_.loc[all_["nunique"] == 1, "first"].items()}


def in_service(x: dict) -> bool:
    """Whether a leg carried passengers. An empty flight to a hangar does not show an aircraft is well."""
    m = CALLSIGN.match(x["cs"])
    return x["cs"][:3] in AIRLINES and not (m and int(m[2]) >= CARGO) and (x["o"] is None or x["o"] != x["d"])


def named(fl: int, o: str, d: str, listed: set) -> str:
    """Why a flight number is barred, or "". `listed` mixes ids from exclusions.json with bare numbers from the FAA."""
    if any(isinstance(i, str) and (i[2:] == f"{fl}-{o}-{d}" or i[2:].startswith(f"{fl}-{o}-{d}-")) for i in listed):
        return "listed in exclusions.json"
    return "in an FAA incident statement" if fl in listed else ""


def barred(date: str, reported: dict[str, set[int]]) -> set:
    """Flights on a day that are known to have had an incident. A late one can have it the next day."""
    listed = json.loads(Path("data/reference/exclusions.json").read_text()).get(date, [])
    return {*listed, *reported.get(date, ()), *reported.get(shift(date, 1), ())}


def hold(row: dict, planes: dict[str, list[dict]], end: float, listed: set, cases: dict[str, set[str]], weather) -> str:
    """Why a flight is kept off the page, or "". The tests official days get (accidents.py, ntsb.py), and one more:
    a flight that went elsewhere in good weather had some other trouble, perhaps a sick passenger, that no track shows."""
    first = row["first"]
    if why := named(int(CALLSIGN.match(row["cs"])[2]), row["o"], row["d"], listed):
        return why
    if row["alarm"] or first is not None and first["alarm"]:
        return "signalled an emergency"
    # The aircraft that turned back is the one to ask about, as well as the one that finished the trip.
    for t, trouble in [(row, row["at"] is not None and first is None)] + ([(first, True)] if first is not None else []):
        if case := cases.get(tail(t["plane"])):
            return f"aircraft is in NTSB case {', '.join(sorted(case))}"
        later = [x["off"] for x in planes[t["plane"]][t["end"] + 1:] if in_service(x)]
        quiet = ((later[0] if later else end) - t["stop"]) / 86400
        # Tracks end about a week on, too soon to see a whole quiet week. Three days and counting is enough to wait.
        if quiet >= (QUIET_AFTER_TROUBLE if trouble or not later else QUIET):
            return f"aircraft did not fly again for {'' if later else 'at least '}{int(quiet)} days"
        if trouble and not later:
            return "went wrong, and the aircraft has not been seen since"
    if row["at"] is not None or first is not None:
        bad = weather.bad(row["d"], (first or row)["start"] + row["air"] * 60)
        if not bad:
            return "did not get there, and " + ("the weather there was fine" if bad is False else "there is no weather record to say why")
    return ""


def blind(days: dict[str, list[dict]], date: str) -> bool:
    """Whether the receivers missed part of a US day, from breakfast in the east to supper in the west. Flights
    in the air at the time then seem to land in the wrong place, and the evening's worst are not seen at all."""
    start = datetime.fromisoformat(date).replace(tzinfo=timezone.utc).timestamp() + 12 * 3600
    seen = Counter(int((x["off"] - start) // 3600) for d in (date, shift(date, 1)) for x in days[d])
    return min(seen[h] for h in range(14)) < HOURLY


def build(tracks, date: str, ticket: dict, records: list, typical_taxi: dict, served: set[str] | None = None,
          reported: dict[str, set[int]] | None = None) -> dict:
    """The candidates for one US day. Uses whichever days around it are already downloaded.
    `served` is the airports with passenger flights: airlines here also fly freight, from others."""
    days = {d: tracks.day(d) for n in range(-WINDOW, WINDOW + 2) if tracks.have(d := shift(date, n))}
    missing = [d for d in (date, shift(date, 1)) if d not in days]
    if missing or len(days) < SEEN + 2:
        raise LookupError(f"tracks for {', '.join(missing) or 'enough nearby days'} have not been downloaded")
    if blind(days, date):
        return {"date": date, "compared": 0, "days": len(days), "flights": [], "held": {}}
    airports = json.loads(Path("data/reference/airports.json").read_text())
    clock, weather = Clock(airports), Weather()
    planes = join(days)
    end = max(x["on"] for mine in planes.values() for x in mine)
    found = estimate(trips(planes, clock, airports), date, typical_taxi)
    listed = barred(date, reported or {})
    cases = defaultdict(set)
    for when, reg, case in records:
        if when in {shift(date, n) for n in (-1, 0, 1)}:
            cases[reg].add(case)
    day = (pd.Timestamp(date) - pd.Timestamp(EPOCH)).days * 1440
    out, held = [], {}
    # One number can cover several legs of one bad day. Its worst is enough.
    for row in found[~found["moved"]].drop_duplicates("cs").to_dict("records"):
        if len(out) == LISTED:
            break
        if served and not {row["o"], row["d"]} <= served:
            continue
        row = {k: None if isinstance(v, float) and pd.isna(v) else v for k, v in row.items()}
        m = CALLSIGN.match(row["cs"])
        op, n = AIRLINES[m[1]], int(m[2])
        al = ticket.get((op, n)) or ticket.get((op, 0), op)
        if why := hold(row, planes, end, listed, cases, weather):
            held[f"{al}{n}-{row['o']}-{row['d']}"] = why
            continue
        first = row["first"]
        out.append({"al": al, "fl": n, "op": op, "o": row["o"], "d": row["d"], "late": round(row["late"]),
                    "usual_off": round(row["usual_off"]), "usual_on": round(row["usual_on"]),
                    "off": row["off"] - day, "on": row["on"] - day, "at": row["at"],
                    "first_off": first["off"] - day if first is not None and first["sure"] else None})
    return {"date": date, "compared": len(found), "days": len(days), "flights": out, "held": held}


def due(tracks, published: dict, latest: str) -> list[str]:
    """Days to build or build again: not official yet, and with more days of tracks around them than last time.
    A second look a few days on sees new timetables, and aircraft that never flew again."""
    have = set(tracks.days())
    near = lambda d: sum(shift(d, n) in have for n in range(-WINDOW, WINDOW + 2))  # noqa: E731
    return [d for d in sorted(have) if d > latest and shift(d, 1) in have and near(d) >= SEEN + 2
            and near(d) > published.get(d, {}).get("days", 0)]


def publish(built: list[dict], path: Path, review: Path, latest: str = "", reported: dict[str, set[int]] | None = None) -> None:
    """Add days to the published list. Why flights were held is for people, not the site.
    Days up to `latest` have official reports now, so they go, as does any flight since found to have had an incident."""
    load = lambda p: json.loads(p.read_text()) if p.exists() else {}  # noqa: E731
    days, held = load(path).get("days", {}), load(review)
    for b in built:
        days[b["date"]] = {k: b[k] for k in ("compared", "days", "flights")}
        held[b["date"]] = b["held"]
    days = {d: days[d] for d in sorted(days) if d > latest}
    for d, x in days.items():
        listed = barred(d, reported or {})
        why = {f"{f['al']}{f['fl']}-{f['o']}-{f['d']}": named(f["fl"], f["o"], f["d"], listed) for f in x["flights"]}
        x["flights"] = [f for f, w in zip(x["flights"], why.values()) if not w]
        held[d] = held.get(d, {}) | {i: w for i, w in why.items() if w}
    for p, text in ((path, json.dumps({"source": "adsb.lol", "source_url": PAGE, "days": days}, separators=(",", ":"))),
                    (review, json.dumps({d: held[d] for d in sorted(held) if held[d]}, indent=1) + "\n")):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

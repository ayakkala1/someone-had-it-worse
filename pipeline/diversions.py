"""Yesterday's diverted flights, from aircraft tracks. Facts only: no scores, no jokes.

A diversion is often somebody's emergency. So a flight is listed only when
  * the same flight number, from the same airport, always went somewhere else in the
    surrounding week, and was seen doing so at least twice,
  * the aircraft then flew on to that usual destination, or came back to where it
    started and has flown again since,
  * it never signalled an emergency, and nobody has listed it in exclusions.json.
Tracks carry no destination, which is why the first two are needed at all.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import date as Date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .providers.adsblol import AIRLINES, CALLSIGN, PAGE
from .providers.base import ProviderUnavailable
from .reference.timezones import zone

# Days before, whose routes (with the day after) say where a flight usually goes. All are
# required: airlines run different schedules by weekday. Replayed on official records for four
# months of 2026, a full week let through 10 false diversions; the day after alone, over 600.
HISTORY = 7
KEEP = 14               # days before this one to leave in the cache: suspects.py compares a week either side
SIGHTINGS = 2
SEAM = 180          # seconds either side of midnight UTC, where one file ends and the next begins
UNSEEN = 600        # seconds out of sight; longer, and it may have landed somewhere unrecorded
ONWARD = 24 * 3600
FLOWN = 600         # a shorter "flight" is a glitch in the track
RETURN = (1200, 7000)   # a return must last this many seconds and climb this many feet: parked
                        # aircraft sometimes seem to "fly" a few hundred feet up for minutes
STOP = 900          # so is a stop shorter than this before leaving again


def shift(day: str, n: int) -> str:
    return (Date.fromisoformat(day) + timedelta(days=n)).isoformat()


def join(days: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """Legs by aircraft, with flights cut in two by midnight UTC put back together."""
    planes: dict[str, list[dict]] = defaultdict(list)
    for day in sorted(days):
        midnight = datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp()
        for leg in sorted(days[day], key=lambda x: x["off"]):
            mine = planes[leg["hex"]]
            last = mine[-1] if mine else None
            if last and midnight - last["on"] < SEAM and leg["off"] - midnight < SEAM and not last["d"] and last["cs"] == leg["cs"]:
                last.update(on=leg["on"], d=leg["d"], top=max(last["top"], leg["top"]), alarm=last["alarm"] or leg["alarm"],
                            gap=max(last["gap"], leg["gap"], leg["off"] - last["on"]))
            else:
                mine.append(dict(leg))
    return planes


class Clock:
    def __init__(self, airports: dict):
        self.zones = {c: ZoneInfo(z) for c, a in airports.items() if (z := zone(c, a[3]))}

    def day(self, t: float, code: str) -> str | None:
        z = self.zones.get(code)
        return datetime.fromtimestamp(t, z).date().isoformat() if z else None

    def minute(self, t: float, code: str, date: str) -> int | None:
        """Local minutes since midnight of `date`, the form every other clock on the site takes."""
        if code not in self.zones:
            return None
        wall = datetime.fromtimestamp(t, self.zones[code]).replace(tzinfo=None)
        return int((wall - datetime.fromisoformat(date)).total_seconds() // 60)


def usual(planes: dict[str, list[dict]], clock: Clock, date: str) -> dict[tuple[str, str], str]:
    """Where each flight number goes from each airport on other days, when those days agree."""
    seen = defaultdict(list)
    for mine in planes.values():
        for x in mine:
            if x["o"] and x["d"] and x["o"] != x["d"] and x["gap"] < UNSEEN and clock.day(x["off"], x["o"]) != date:
                seen[x["cs"], x["o"]].append(x["d"])
    return {k: v[0] for k, v in seen.items() if len(v) >= SIGHTINGS and len(set(v)) == 1}


def find(planes: dict[str, list[dict]], routes: dict[tuple[str, str], str], clock: Clock, date: str,
         excluded: set[str] = frozenset()) -> list[dict]:
    # The lists name the airline on the ticket; tracks name the one flying. The rest of the id is the same.
    skip = {i[2:] for i in excluded}
    out = []
    for mine in planes.values():
        for i, x in enumerate(mine):
            m, to = CALLSIGN.match(x["cs"]), routes.get((x["cs"], x["o"]))
            if not (m and to and x["d"]) or x["d"] == to or clock.day(x["off"], x["o"]) != date:
                continue
            later = [y for y in mine[i + 1:] if CALLSIGN.match(y["cs"])]
            if not later or x["alarm"] or x["gap"] >= UNSEEN or f"{int(m[2])}-{x['o']}-{to}" in skip:
                continue
            nxt = later[0]
            onward = nxt["o"] == x["d"] and nxt["d"] == to and nxt["off"] - x["on"] < ONWARD
            if x["on"] - x["off"] < FLOWN or nxt["off"] - x["on"] < STOP:
                continue
            if x["d"] == x["o"] and (x["on"] - x["off"] < RETURN[0] or x["top"] < RETURN[1]):
                continue
            if nxt["alarm"] or not (onward or x["d"] == x["o"]):
                continue
            out.append({
                "al": AIRLINES[m[1]], "fl": int(m[2]), "o": x["o"], "to": to, "at": x["d"],
                "off": clock.minute(x["off"], x["o"], date), "landed": clock.minute(x["on"], x["d"], date),
                "onward_off": clock.minute(nxt["off"], x["d"], date) if onward else None,
                "onward_on": clock.minute(nxt["on"], to, date) if onward else None})
    # A flight can return once and divert later, but returning over and over is a broken track.
    back = Counter((f["al"], f["fl"], f["o"]) for f in out if f["at"] == f["o"])
    return sorted((f for f in out if f["at"] != f["o"] or back[f["al"], f["fl"], f["o"]] == 1), key=lambda f: (f["off"], f["al"], f["fl"]))


def build(tracks, date: str, fetch: int) -> dict:
    """The page for one US day. `fetch` limits how many missing earlier days one run may download."""
    must = [date, shift(date, 1)]
    older = [shift(date, -n) for n in range(1, HISTORY + 1)]
    days = {d: tracks.day(d) for d in must}
    for d in older:
        if tracks.have(d) or fetch > 0:
            fetch -= not tracks.have(d)
            days[d] = tracks.day(d)
    if len(days) < HISTORY + 2:
        raise ProviderUnavailable(f"only {len(days) - 2} of {HISTORY} earlier days of routes are ready for {date}")
    airports = json.loads(Path("data/reference/airports.json").read_text())
    listed = json.loads(Path("data/reference/exclusions.json").read_text())
    clock, planes = Clock(airports), join(days)
    routes = usual(planes, clock, date)
    flown = [x for mine in planes.values() for x in mine
             if x["o"] and CALLSIGN.match(x["cs"]) and clock.day(x["off"], x["o"]) == date]
    checked = sum((x["cs"], x["o"]) in routes and bool(x["d"]) for x in flown)
    tracks.prune({shift(date, n) for n in range(-KEEP, 2)})
    return {"date": date, "source": "adsb.lol", "source_url": PAGE, "seen": len(flown), "checked": checked,
            "flights": find(planes, routes, clock, date, set(listed.get(date, [])))}

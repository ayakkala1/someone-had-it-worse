"""Deterministic commentary. No LLM, no randomness, no unverified claims.

Output is compact references into templates.json ([pool, variant, params...]).
The frontend holds the same file and renders the sentence, so 22,000 flights a
day can each have a story without storing 22,000 essays.
"""
from __future__ import annotations

import json
import zlib
from datetime import date as Date
from pathlib import Path

T = json.loads((Path(__file__).parent / "templates.json").read_text())


def dur(m) -> str:
    m = int(round(m))
    h, r = divmod(m, 60)
    parts = ([f"{h} hour{'s' if h != 1 else ''}"] if h else []) + \
            ([f"{r} minute{'s' if r != 1 else ''}"] if r or not h else [])
    return " ".join(parts)


def dur_adj(m) -> str:
    """'74-minute', '14-hour'. Exact below two hours, nearest hour above."""
    m = int(round(m))
    return f"{m}-minute" if m < 120 else f"{int(m / 60 + 0.5)}-hour"


def dur_near(m) -> str:
    n, unit = dur_adj(m).split("-")
    return f"{n} {unit}s"


class Picker:
    """Rotates by calendar day, so one pool never repeats on consecutive days."""

    def __init__(self, date: str, salt: str = ""):
        self.n = Date.fromisoformat(date).toordinal() + (zlib.crc32(salt.encode()) if salt else 0)

    def __call__(self, pool: str, size: int) -> int:
        return (self.n + zlib.crc32(pool.encode())) % size


def _day(f, minute) -> int:
    return int(minute // 1440)


def _tz(f):
    return f["sched_arr"] - f["sched_dep"] - f["sched_elapsed"]


def timeline(f: dict, pick: Picker) -> list[list]:
    """[kind, local minute or None, pool, variant, params...] in true order."""
    ev = []     # (absolute origin-clock minute for sorting, row)

    def add(kind, minute, pool, *params, at=None, after=0.0):
        row = [kind, None if minute is None else int(minute), pool, pick(pool, len(T["timeline"][pool])), *params]
        ev.append(((minute if at is None else at) + after, row))

    late = f["arr_delay"] if f["arr_delay"] is not None else 0
    trouble = late > 30 or f["cancelled"] or f["diverted"] or f["gate_return_min"] is not None
    add("sched_dep", f["sched_dep"], "sched_dep" if trouble else "sched_dep_fine", after=-.5)
    returned = f["first_dep"] is not None and f["gate_return_min"]
    last = f["sched_dep"]
    if returned:
        add("first_dep", f["first_dep"], "first_dep")
        last = f["first_dep"]
        # A return time is only derivable when there was a single stint.
        if f["gate_return_min"] == f["gate_return_longest"]:
            last = f["first_dep"] + f["gate_return_min"]
            add("back_gate", last, "back_gate")
        else:
            add("back_gate", None, "back_gate_many", dur(f["gate_return_min"]), at=last, after=.05)
    if f["dep"] is not None and not (f["cancelled"] and returned):
        d = f["dep_delay"]
        pool = ("dep_again" if returned else "dep_early" if d < 0 else "dep_ontime" if d < 15
                else "dep_late" if d < 180 else "dep_verylate")
        add("dep", f["dep"], pool, *([dur(d)] if pool in ("dep_late", "dep_verylate") else []), after=.1)
        last = f["dep"]
    if f["wheels_off"] is not None and not f["cancelled"]:
        pool = ("off_nextday" if _day(f, f["wheels_off"]) > _day(f, f["sched_dep"])
                else "off_long" if f["taxi_out"] >= 45 else "off")
        add("off", f["wheels_off"], pool, *([dur(f["taxi_out"])] if pool == "off_long" else []), after=.2)
        last = f["wheels_off"]
    if f["cancelled"]:
        w = f["gate_return_min"]
        add("cancelled", None, "cancelled_waited" if w else "cancelled",
            *([dur(w)] if w else []), at=last, after=1)
        return [r for _, r in sorted(ev, key=lambda t: t[0])]
    if f["diverted"]:
        home = f["div_airports"][:1] == [f["origin"]]
        add("div_on", f["div_on"], "div_origin" if home else "div_on", at=last, after=.3)
        if f["div_off"] is not None:
            add("div_off", f["div_off"], "div_off", at=last, after=.4)
        if not f["div_reached"]:
            add("stranded", None, "stranded", at=last, after=.5)
            return [r for _, r in sorted(ev, key=lambda t: t[0])]
    if f["arr"] is not None:
        tz = _tz(f)
        # During a diversion the clocks at the stop are bare, so the scheduled
        # arrival cannot be placed among them honestly. Leave it out.
        if late > 30 and not f["diverted"]:
            add("sched_arr", f["sched_arr"], "sched_arr", at=f["sched_arr"] - tz)
        if f["wheels_on"] is not None:
            add("on", f["wheels_on"], "on", at=f["wheels_on"] - tz, after=.5)
        pool = ("arr_nextday" if _day(f, f["arr"]) > _day(f, f["sched_arr"]) and late > 30
                else "arr_late" if late > 15 else "arr_early" if late <= -20 else "arr_ontime")
        add("arr", f["arr"], pool, *([dur(abs(late))] if pool in ("arr_late", "arr_early") else []),
            at=f["arr"] - tz, after=.6)
    return [r for _, r in sorted(ev, key=lambda t: t[0])]


def deck(f: dict, pick: Picker) -> list:
    """The one-line verdict under the flight number."""
    late = f["arr_delay"] or 0
    if f["cancelled"]: pool = "cancelled"
    elif f["diverted"] and not f["div_reached"]: pool = "stranded"
    elif f["diverted"]: pool = "boomerang" if f["div_airports"][:1] == [f["origin"]] else "diverted"
    elif f["gate_return_min"] and late > 30: pool = "gate_return"
    elif late > 60 and _day(f, f["arr"]) > _day(f, f["sched_arr"]): pool = "nextday"
    elif f["taxi_out"] and f["taxi_out"] >= 75: pool = "taxi"
    elif late >= 120: pool = "late"
    elif late > 15: pool = "minor"
    elif late <= -25: pool = "early"
    else: pool = "fine"
    return [pool, pick(pool, len(T["deck"][pool]))]


def ground_minutes(f: dict):
    """Away from the gate without flying, before first leaving the ground."""
    if f["taxi_out"] is None and f["gate_return_min"] is None:
        return None
    return (f["taxi_out"] or 0) + (f["gate_return_min"] or 0)


WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def weekday(date: str, minute) -> str:
    return WEEKDAYS[(Date.fromisoformat(date).weekday() + int(minute // 1440)) % 7]


def perspective(f: dict, pick: Picker, limit: int = 5) -> list[list]:
    """Candidates with a surprise value; the best `limit` are kept, best first.

    Every number is recomputable from the flight's own record.
    """
    c: list[tuple[float, list]] = []

    def add(value, key, *params):
        c.append((value, [key, pick(key, len(T["perspective"][key]["text"])), *[str(p) for p in params]]))

    late, ground, air = f["arr_delay"], ground_minutes(f), f["air"]
    if f["cancelled"]:
        if f["gate_return_min"]:
            add(9, "waited_nothing", int(f["gate_return_min"]))
        if f["distance"]:
            add(5, "no_flight", f"{int(f['distance']):,}")
    if f["diverted"]:
        add(10, "nowhere") if f["div_airports"][:1] == [f["origin"]] else add(8.5, "elsewhere")
    if ground and air and not f["diverted"] and ground / air >= 1.2 and ground >= 45:
        add(9.5, "ground_ratio", f"{ground / air:.1f}")
    elif ground and ground >= 60 and not f["cancelled"]:
        add(6 + min(ground, 240) / 80, "ground_min", int(ground))
    if late is not None:
        journey = f["sched_elapsed"] + late     # scheduled departure to actual arrival
        if late >= 60:
            ratio = journey / f["sched_elapsed"]
            if ratio >= 1.8:
                add(5 + min(ratio, 12) / 3, "commitment", dur_adj(f["sched_elapsed"]), dur_adj(journey), dur_near(f["sched_elapsed"]), dur_near(journey))
            if f["distance"]:
                mph = f["distance"] / (journey / 60)
                if mph < 75:
                    add(8.2 - mph / 25, "mph", int(round(mph)), f"{int(f['distance']):,}")
        if late >= 240:
            add(4.5, "films", int(late // 120))
        if f.get("beaten"):
            add(6 + min(f["beaten"], 9) / 3, "beaten", f["beaten"], "flight" if f["beaten"] == 1 else "flights")
        if late > 60 and _day(f, f["arr"]) > _day(f, f["sched_arr"]):
            add(5.5, "calendar", weekday(f["date"], f["arr"]), weekday(f["date"], f["sched_dep"]))
        if f.get("drive_min") and late >= 30:
            times = journey / f["drive_min"]
            if times >= 2: add(7 + min(times, 9) / 4, "drive", int(times), dur(f["drive_min"]))
            elif times > 1.1: add(6, "drive_once", dur(journey - f["drive_min"]), dur(f["drive_min"]))
        if f["dep_delay"] is not None and f["dep_delay"] <= -1 and late >= 120:
            add(8.8, "early_exit", int(-f["dep_delay"]), dur(late))
        if (f["cause_late_aircraft"] or 0) >= 60:
            add(4.8, "knock_on", dur(f["cause_late_aircraft"]))
        if not c:
            if late > 15: add(1, "ordinary", dur(late))
            elif late <= -20: add(1, "early", dur(-late))
            else: add(1, "punctual")
    c.sort(key=lambda t: -t[0])
    picked = [row for _, row in c]
    if any(r[0] == "drive" for r in picked) and any(r[0] == "commitment" for r in picked) and limit <= 3:
        picked = [r for r in picked if r[0] != "commitment"]
    # "1 minutes early" is not deadpan, it is a bug.
    picked = [r for r in picked if not (r[0] == "early_exit" and r[2] == "1")]
    return picked[:limit]


def render(section: str, ref: list, ctx: dict | None = None) -> str:
    """Reference to sentence. Mirrors frontend/src/utils/story.ts; used by tests and share pages."""
    if section == "timeline":
        pool, i, params = ref[2], ref[3], ref[4:]
        text = T["timeline"][pool][i]
    elif section == "deck":
        text, params = T["deck"][ref[0]][ref[1]], []
    else:
        text, params = T["perspective"][ref[0]]["text"][ref[1]], ref[2:]
    for n, p in enumerate(params):
        text = text.replace("{%d}" % n, str(p))
    for k, v in (ctx or {}).items():
        text = text.replace("{%s}" % k, str(v))
    return text

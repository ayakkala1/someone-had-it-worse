"""Airport weather observations (METARs), from Iowa State University's public archive.

Free, no key. Used for one question: when a flight went somewhere else, was the weather bad
where it was going? If not, something else was wrong, and suspects.py leaves the flight out.
"""
from __future__ import annotations

import csv
import fcntl
import io
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

URL = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
FIELDS = ["vsby", "gust", "skyc1", "skyl1", "skyc2", "skyl2", "skyc3", "skyl3", "wxcodes"]
# Outside the lower 48 the archive uses four-letter codes. Any airport it does not know has no weather, so its diversions are held.
CODES = {"ANC": "PANC", "FAI": "PAFA", "JNU": "PAJN", "KTN": "PAKT", "SIT": "PASI", "BET": "PABE", "ADQ": "PADQ", "OTZ": "PAOT",
         "OME": "PAOM", "BRW": "PABR", "SCC": "PASC", "HNL": "PHNL", "OGG": "PHOG", "KOA": "PHKO", "LIH": "PHLI", "ITO": "PHTO",
         "SJU": "TJSJ", "BQN": "TJBQ", "PSE": "TJPS", "STT": "TIST", "STX": "TISX", "DJT": "PBI"}

VISIBILITY = 3      # miles, and
CEILING = 1000      # feet: below either, pilots land on instruments
GUST = 30           # knots
PAUSE = 1           # seconds between requests
BEFORE, AFTER = 90 * 60, 60 * 60    # crews give up on an airport before they reach it, or after circling


def parse(text: str) -> list[dict]:
    out = []
    for m in csv.DictReader(io.StringIO(text)):
        ceilings = [float(m[f"skyl{i}"]) for i in "123" if m[f"skyc{i}"] in ("BKN", "OVC", "VV") and m[f"skyl{i}"]]
        out.append({"at": datetime.strptime(m["valid"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp(),
                    "vis": float(m["vsby"] or 99), "ceiling": min(ceilings, default=99999), "gust": float(m["gust"] or 0),
                    "codes": (m["wxcodes"] or "").split()})
    return out


def bad(seen: list[dict]) -> bool:
    """Whether any of these observations could close an airport to a flight."""
    return any(m["vis"] < VISIBILITY or m["ceiling"] < CEILING or m["gust"] >= GUST
               or any("TS" in c or "FZ" in c or "SN" in c or "PL" in c or c == "+RA" for c in m["codes"]) for m in seen)


class Weather:
    def __init__(self, cache: Path = Path(".cache/weather")):
        self.cache = cache

    def _day(self, code: str, day: datetime) -> list[dict]:
        path = self.cache / f"{code}-{day:%Y-%m-%d}.csv"
        if path.exists():
            return parse(path.read_text())
        after = day + timedelta(days=1)
        ask = [("station", CODES.get(code, code)), *[("data", f) for f in FIELDS], ("tz", "Etc/UTC"), ("format", "onlycomma"),
               ("latlon", "no"), ("missing", "empty"), ("trace", "empty"), ("report_type", 3), ("report_type", 4),
               ("year1", day.year), ("month1", day.month), ("day1", day.day), ("year2", after.year), ("month2", after.month), ("day2", after.day)]
        self.cache.mkdir(parents=True, exist_ok=True)
        # Days are built side by side, and the archive refuses callers who do not take turns.
        with open(self.cache / "lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            for n in range(5):
                time.sleep(PAUSE * 4 ** min(n, 2))
                try:
                    r = requests.get(URL, params=ask, timeout=40)
                    if r.ok and r.text.startswith("station,"):
                        break
                except requests.RequestException:
                    pass
            else:
                raise LookupError("the weather archive did not answer")
        got = parse(r.text)
        if got and datetime.now(timezone.utc) > after + timedelta(hours=3):
            path.write_text(r.text)
        return got

    def bad(self, code: str, due: float) -> bool | None:
        """Whether the weather was bad at an airport around a time. None if nobody can say."""
        lo, hi = due - BEFORE, due + AFTER
        days = {datetime.fromtimestamp(t, timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0) for t in (lo, hi)}
        seen = [m for d in sorted(days) for m in self._day(code, d) if lo <= m["at"] <= hi]
        return bad(seen) if seen else None

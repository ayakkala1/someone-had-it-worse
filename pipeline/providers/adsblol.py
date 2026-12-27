"""adsb.lol daily aircraft tracks: free, no key, Open Database License.

One release per UTC day, about 3.5 GB, posted a few hours after the day ends.
Volunteers' receivers record where aircraft were. There are no schedules,
destinations, delays or cancellations in it, and coverage near the ground is
too patchy to tell a gate return from a queue (docs/data-sources.md), so this is
not a FlightProvider. It yields airborne legs, which diversions.py reads.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import tarfile
import zlib
from concurrent.futures import ProcessPoolExecutor
from datetime import date as Date
from functools import lru_cache
from pathlib import Path

import requests

from .base import ProviderUnavailable

REPO = "adsblol/globe_history_{y}"
PAGE = "https://www.adsb.lol/docs/open-data/historical/"
# ICAO callsign prefix -> the two-letter code used everywhere else on the site.
AIRLINES = {"AAL": "AA", "DAL": "DL", "UAL": "UA", "SWA": "WN", "ASA": "AS", "JBU": "B6", "NKS": "NK",
            "FFT": "F9", "AAY": "G4", "HAL": "HA", "SKW": "OO", "ENY": "MQ", "RPA": "YX", "EDV": "9E",
            "JIA": "OH", "PDT": "PT", "ASH": "YV", "GJS": "G7", "QXE": "QX", "UCA": "C5", "AWI": "ZW"}
CALLSIGN = re.compile(r"^(" + "|".join(AIRLINES) + r")(\d{1,4})$")
QUICK = re.compile(rb'"flight" *: *"(?:' + "|".join(AIRLINES).encode() + rb")\d")
LEG = ["hex", "cs", "off", "on", "o", "d", "gap", "top", "alarm"]     # rows in the cached files
LOW = 10_000        # feet: an end of a track above this says nothing about an airport
NEAR = 10           # km
THIN = 4000         # airliners seen in a day; about 5,800 is usual, and December 18, 2026 had 2,586
BUSY = [0, 1, *range(12, 24)]     # UTC hours when at least 800 US flights leave, even at Christmas
HOURLY = 300
BLIND = 3 * 3600    # seconds


@lru_cache
def _grid() -> dict:
    grid: dict = {}
    for code, (lat, lon, *_) in json.loads(Path("data/reference/airports.json").read_text()).items():
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                grid.setdefault((math.floor(lat) + i, math.floor(lon) + j), []).append((code, lat, lon))
    return grid


def airport(lat: float, lon: float) -> str | None:
    best = min(((math.hypot((lon - o) * 111.2 * math.cos(math.radians(lat)), (lat - a) * 111.2), c)
                for c, a, o in _grid().get((math.floor(lat), math.floor(lon)), ())), default=(math.inf, None))
    return best[1] if best[0] <= NEAR else None


def legs(trace: dict) -> list[list]:
    """Airborne legs of one aircraft in one UTC day, as LEG rows."""
    cs, alarm, points = None, False, []
    for p in trace.get("trace", []):
        info = p[8] if len(p) > 8 and isinstance(p[8], dict) else {}
        if info.get("flight"):
            cs = info["flight"].strip()
        if "squawk" in info or "emergency" in info:
            alarm = info.get("squawk") in ("7500", "7700") or info.get("emergency") not in (None, "none")
        points.append((trace["timestamp"] + p[0], p[1], p[2], p[3], cs, alarm))

    runs, run = [], []
    for q in points:
        if q[3] is None:
            continue
        ground = q[3] == "ground"
        if run:
            last, quiet = run[-1], q[0] - run[-1][0]
            # Out of sight while low, or back under another number: a new flight.
            if ground or (quiet > 1200 and last[3] < 15_000) or (quiet > 600 and q[4] != last[4]):
                runs.append(run)
                run = []
        if not ground:
            run.append(q)
    runs.append(run)

    out = []
    for r in runs:
        names = [q[4] for q in r if q[4]]
        if len(r) < 5 or not names:
            continue
        a, b = r[0], r[-1]
        out.append([trace["icao"], max(sorted(set(names)), key=names.count), round(a[0]), round(b[0]),
                    airport(a[1], a[2]) if a[3] < LOW else None, airport(b[1], b[2]) if b[3] < LOW else None,
                    round(max(y[0] - x[0] for x, y in zip(r, r[1:]))), max(q[3] for q in r), any(q[5] for q in r)])
    return out


def _read(files: list, at: int, n: int) -> bytes:
    """`n` bytes at offset `at` of the pieces laid end to end. `files` holds (handle, size)."""
    out = b""
    for f, size in files:
        if at < size and n > 0:
            f.seek(at)
            got = f.read(min(n, size - at))
            out, n, at = out + got, n - len(got), 0
        else:
            at -= size
    return out


def _open(parts: list[Path]) -> list:
    return [(open(p, "rb"), p.stat().st_size) for p in parts]


class _Joined:
    """The release is one tar cut into pieces. Seeking lets its index be walked without reading it all."""
    def __init__(self, parts): self.files, self.at = _open(parts), 0
    def tell(self): return self.at
    def seek(self, to, whence=0): self.at = to if whence == 0 else self.at + to; return self.at
    def read(self, n):
        got = _read(self.files, self.at, n)
        self.at += len(got)
        return got


def _job(job) -> list[list]:
    parts, places = job
    files, out = _open(parts), []
    for at, n in places:
        raw = _read(files, at, n)
        try:
            raw = zlib.decompress(raw, 47) if raw[:2] == b"\x1f\x8b" else raw
            if QUICK.search(raw):       # most aircraft are not airliners; skip them before parsing
                out += legs(json.loads(raw))
        except (zlib.error, ValueError) as e:       # one aircraft's file, damaged before it was posted
            print(f"::warning::skipped a damaged track file: {e}")
    for f, _ in files:
        f.close()
    return out


def extract(parts: list[Path], workers: int) -> list[list]:
    with tarfile.open(fileobj=_Joined(parts), mode="r:") as t:
        places = [(m.offset_data, m.size) for m in t if m.isfile() and "trace_full" in m.name]
    jobs = [(parts, places[i:i + 200]) for i in range(0, len(places), 200)]
    with ProcessPoolExecutor(max_workers=workers) as ex:
        return sorted((leg for got in ex.map(_job, jobs) for leg in got), key=lambda x: (x[0], x[2]))


def merge(main: list[list], spare: list[list]) -> list[list]:
    """Fill a day that was posted incomplete from the project's second copy of it.

    The copies cut flights at slightly different moments. Where two overlap, the one seen from
    end to end is kept, and otherwise the main one.
    """
    off, on, o, d, gap = (LEG.index(k) for k in ("off", "on", "o", "d", "gap"))
    # Out of sight this long, a track has usually swallowed a landing and another takeoff.
    pool = [(not (x[o] and x[d]), n, x) for n, legs_ in enumerate((main, spare)) for x in legs_ if not (n and x[gap] >= BLIND)]
    kept: dict[str, list[list]] = {}
    for _, _, x in sorted(pool, key=lambda p: (p[0], p[1], p[2][off])):
        mine = kept.setdefault(x[0], [])
        if all(x[off] >= y[on] or x[on] <= y[off] for y in mine):
            mine.append(x)
    return sorted((x for mine in kept.values() for x in mine), key=lambda x: (x[0], x[off]))


def thin(rows: list[list]) -> bool:
    """Whether aircraft, or some busy US hours, are missing from a day."""
    hours = [int(x[LEG.index("off")] // 3600 % 24) for x in rows]
    return len({x[0] for x in rows}) < THIN or min(map(hours.count, BUSY)) < HOURLY


class Tracks:
    def __init__(self, cache: str | Path = ".cache/tracks", workers: int = 4):
        self.cache, self.workers = Path(cache), workers

    def path(self, day: str) -> Path:
        return self.cache / f"legs_{day}.json"

    def have(self, day: str) -> bool:
        return self.path(day).exists()

    def days(self) -> list[str]:
        return sorted(p.stem[5:] for p in self.cache.glob("legs_*.json"))

    def _assets(self, day: str, copy: str = "prod") -> list[dict]:
        tag = f"v{day.replace('-', '.')}-planes-readsb-{copy}-0"
        # The token only raises GitHub's request limit; it is not sent to the download host.
        token = os.environ.get("GITHUB_TOKEN")
        r = requests.get(f"https://api.github.com/repos/{REPO.format(y=day[:4])}/releases/tags/{tag}", timeout=60,
                         headers={"Authorization": f"Bearer {token}"} if token else {})
        if r.status_code == 404:
            raise ProviderUnavailable(f"adsb.lol has not posted {day}")
        r.raise_for_status()
        got = sorted((a for a in r.json()["assets"] if re.search(r"\.tar(\.a[a-z])?$", a["name"])), key=lambda a: a["name"])
        if not got:
            raise ProviderUnavailable(f"adsb.lol has no files for {day}")
        return got

    def day(self, day: str) -> list[dict]:
        """Legs in one UTC day. Only the small result is kept; the download is deleted."""
        Date.fromisoformat(day)
        if not self.have(day):
            rows = self._fetch(day)
            if thin(rows):
                try:
                    rows = merge(rows, self._fetch(day, "staging"))
                except ProviderUnavailable as e:
                    print(f"::warning::{day} is incomplete, and {e}")
            self.save(day, rows)
        return [dict(zip(LEG, row)) for row in json.loads(self.path(day).read_text())]

    def _fetch(self, day: str, copy: str = "prod") -> list[list]:
        self.cache.mkdir(parents=True, exist_ok=True)
        parts = []
        try:
            for a in self._assets(day, copy):
                path = self.cache / f"{day}.{len(parts)}.part"
                parts.append(path)
                digest = hashlib.sha256()
                with requests.get(a["browser_download_url"], stream=True, timeout=120) as r, open(path, "wb") as f:
                    r.raise_for_status()
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
                        digest.update(chunk)
                if path.stat().st_size != a["size"] or a.get("digest") not in (None, f"sha256:{digest.hexdigest()}"):
                    raise ProviderUnavailable(f"Corrupt adsb.lol download for {day}")
            return extract(parts, self.workers)
        finally:
            for p in parts:
                p.unlink(missing_ok=True)

    def save(self, day: str, rows: list[list]) -> None:
        self.cache.mkdir(parents=True, exist_ok=True)
        tmp = self.path(day).with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, separators=(",", ":")))
        os.replace(tmp, self.path(day))

    def prune(self, keep: set[str]) -> None:
        for p in self.cache.glob("legs_*.json"):
            if p.stem[5:] not in keep:
                p.unlink()

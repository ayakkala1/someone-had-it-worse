"""Driving times between airport pairs up to 450 miles apart, from OSRM's public
server over OpenStreetMap data (c) OpenStreetMap contributors, ODbL.

Islands (ACK, MVY) are dropped: the server would route the car onto a ferry.
OSRM's default car profile is slower than most mapping apps, so "you could have
driven" claims err on the side of the airline. Run rarely: one request a second.
"""
import json, sys, time
from pathlib import Path

import requests

ISLANDS = {"ACK", "MVY"}
pairs = json.loads(Path(sys.argv[1]).read_text())        # {"ABC": ["DEF", ...]}, contiguous US only
air = json.loads(Path("data/reference/airports.json").read_text())
out_path = Path("data/reference/drive_times.json")
out = json.loads(out_path.read_text()) if out_path.exists() else {}
todo = {o: [d for d in ds if d in air and d not in ISLANDS and f"{o}-{d}" not in out] for o, ds in pairs.items() if o in air and o not in ISLANDS}
# One table request covers up to 100 coordinates, so neighbours share requests.
batch, coords, batches = [], set(), []
for o in sorted((o for o in todo if todo[o]), key=lambda c: (round(air[c][1] / 8), air[c][0])):
    need = {o, *todo[o]}
    if len(coords | need) > 95 and batch:
        batches.append((batch, sorted(coords))); batch, coords = [], set()
    batch.append(o); coords |= need
if batch:
    batches.append((batch, sorted(coords)))
print(len(batches), "requests")
for origins, codes in batches:
    pts = ";".join(f"{air[c][1]},{air[c][0]}" for c in codes)
    src = ";".join(str(codes.index(o)) for o in origins)
    r = requests.get(f"https://router.project-osrm.org/table/v1/driving/{pts}?sources={src}",
                     timeout=60, headers={"User-Agent": "flight-misery-report/1.0"})
    if r.ok and r.json().get("code") == "Ok":
        for o, row in zip(origins, r.json()["durations"]):
            for d in todo[o]:
                if row[codes.index(d)]:
                    out[f"{o}-{d}"] = round(row[codes.index(d)] / 60)
    else:
        print("skip", origins, r.status_code, r.text[:80])
    time.sleep(1)
out_path.write_text(json.dumps(out, separators=(",", ":"), sort_keys=True))
print(len(out), "pairs")

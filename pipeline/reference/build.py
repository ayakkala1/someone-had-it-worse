"""One-off builder for data/reference. Rerun only when airports change.

airports.csv: OurAirports (public domain). land: Natural Earth 1:110m (public domain).
"""
import csv, json, sys
from pathlib import Path

src, codes_file, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
want = set(json.loads(codes_file.read_text()))
airports = {}
for a in csv.DictReader(open(src / "airports.csv", encoding="utf-8")):
    c = a["iata_code"]
    if c in want and a["type"] != "closed":
        airports[c] = [round(float(a["latitude_deg"]), 3), round(float(a["longitude_deg"]), 3), a["name"]]
print("airports without coordinates:", sorted(want - set(airports)))
(out / "airports.json").write_text(json.dumps(airports, separators=(",", ":"), sort_keys=True))

rings = []
for f in json.loads((src / "land.json").read_text())["features"]:
    g = f["geometry"]
    for poly in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
        rings.append(poly[0])

def inside(x, y):
    for r in rings:
        hit = False
        for (x1, y1), (x2, y2) in zip(r, r[1:]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                hit = not hit
        if hit:
            return True
    return False

rows = []   # per latitude: [lat, [[start, end], ...]] runs of land at 1 degree spacing
for lat in range(12, 73):
    runs, start = [], None
    for lon in range(-180, -51):
        land = inside(lon + 0.01, lat + 0.01)
        if land and start is None: start = lon
        if not land and start is not None: runs.append([start, lon - 1]); start = None
    if start is not None: runs.append([start, -52])
    if runs: rows.append([lat, runs])
(out / "land.json").write_text(json.dumps(rows, separators=(",", ":")))

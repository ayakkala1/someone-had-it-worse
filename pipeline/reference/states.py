"""US state outlines from Natural Earth 1:110m (public domain), one decimal. Usage: <geojson>"""
import json, sys
from pathlib import Path
lines = []
for f in json.loads(Path(sys.argv[1]).read_text())["features"]:
    g = f["geometry"]
    for poly in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
        flat = [c for x, y in poly[0] for c in (round(x, 1), round(y, 1))]
        if len(flat) >= 8: lines.append(flat)
Path("data/reference/states.json").write_text(json.dumps(lines, separators=(",", ":")))
print(len(lines), Path("data/reference/states.json").stat().st_size)

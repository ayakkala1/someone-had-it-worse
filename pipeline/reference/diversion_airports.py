"""Add airports that appear only as diversion stops. Usage: <ourairports.csv>"""
import csv, json, sys
from pathlib import Path
import pandas as pd

path = Path("data/reference/airports.json")
air = json.loads(path.read_text())
seen = set()
for p in Path(".cache/bts").glob("norm_*.pkl"):
    s = pd.read_pickle(p)["div_airports"]
    for v in s[s != ""].unique(): seen |= set(v.split(","))
rows = {a["iata_code"]: a for a in csv.DictReader(open(sys.argv[1], encoding="utf-8")) if a["iata_code"] in seen - set(air) and a["type"] != "closed"}
for c, a in rows.items():
    region = a["iso_region"].split("-")[1] if a["iso_country"] == "US" else a["iso_country"]
    air[c] = [round(float(a["latitude_deg"]), 3), round(float(a["longitude_deg"]), 3), a["name"], f"{a['municipality']}, {region}"]
print("added", sorted(rows), "still missing", sorted(seen - set(air)))
path.write_text(json.dumps(air, separators=(",", ":"), sort_keys=True))

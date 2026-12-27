"""Turn one day of flights into a report, its indexes and the per-flight lookup."""
from __future__ import annotations

import json
import math
import shutil
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

from ..awards.engine import give
from ..providers.base import Coverage
from ..schema import flight_id
from ..scoring.engine import COMPONENTS, CONFIG, contributions, rank, rankable, score
from ..storytelling.engine import Picker, deck, perspective, timeline
from . import baselines
from .ledger import Ledger

DATA = Path("data")
REVIEW = DATA / "review/held.json"      # for people; the site build does not copy it
SHARDS = 8          # per airline per day; keeps one lookup under ~100 KB
ALL_TIME = 25

# Order matters: lookup rows are arrays in this order (see indexes/meta.json).
FIELDS = ["al", "fl", "op", "o", "d", "sched_dep", "dep", "wheels_off", "wheels_on", "arr", "sched_arr",
          "first_dep", "dep_delay", "arr_delay", "taxi_out", "taxi_in", "air", "sched_elapsed", "distance",
          "gate_return_min", "gate_return_longest", "div_airports", "div_reached", "div_on", "div_off",
          "cancelled", "cancel_code", "causes", "misery", "rank", "worse", "pct", "hist", "parts",
          "beaten", "drive", "tl", "px", "deck"]
RENAME = {"al": "airline", "fl": "flight", "op": "operator", "o": "origin", "d": "dest", "drive": "drive_min"}


def dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":"), ensure_ascii=False))


def _load(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def later_but_sooner(df: pd.DataFrame) -> np.ndarray:
    """Same-route flights scheduled later that arrived earlier. Same destination, same clock."""
    out = np.zeros(len(df), dtype=int)
    pos = np.arange(len(df))
    ok = (df["arr"].notna() & ~df["diverted"]).to_numpy()
    sd, arr = df["sched_dep"].to_numpy(), df["arr"].to_numpy()
    late = (df["arr_delay"] >= 30).to_numpy()
    for _, idx in df.assign(_p=pos).groupby(["origin", "dest"])["_p"]:
        i = idx.to_numpy()
        if len(i) < 2 or not late[i].any():
            continue
        o = i[ok[i]]
        for k in i[late[i]]:
            out[k] = int(((sd[o] > sd[k]) & (arr[o] < arr[k])).sum())
    return out


def listed_ids(name: str, date: str) -> set[str]:
    """Hand-maintained lists. `exclusions` always holds a flight; `cleared` overrules the detector."""
    return set(_load(DATA / f"reference/{name}.json", {}).get(date, []))


def prepare(df: pd.DataFrame, base: dict, drives: dict) -> pd.DataFrame:
    """Score, rank and annotate a day of flights."""
    df = df.copy().reset_index(drop=True)
    ids = [flight_id(a, f, o, d) for a, f, o, d in zip(df.airline, df.flight, df.origin, df.dest)]
    seen: dict[str, int] = {}
    for n, i in enumerate(ids):
        seen[i] = seen.get(i, 0) + 1
        if seen[i] > 1:
            ids[n] = f"{i}-{seen[i]}"
    df["id"] = ids
    df["misery"], sev = score(df, base["typical_taxi"])
    df[[f"sev_{k}" for k in COMPONENTS]] = sev
    date = df["date"].iloc[0]
    df.loc[df["id"].isin(listed_ids("cleared", date)), "held"] = ""
    df.loc[df["id"].isin(listed_ids("exclusions", date)), "held"] = "listed in exclusions.json"
    df["ok"] = rankable(df) & (df["held"] == "")
    df["rank"] = rank(df["misery"], df["ok"])
    df["worse"] = df["rank"] - 1
    n = int(df["ok"].sum())
    better = n - df["misery"].where(df["ok"]).rank(method="max", ascending=False)
    df["pct"] = (100 * better / max(n, 1))
    df["beaten"] = later_but_sooner(df)
    df["drive_min"] = [drives.get(f"{o}-{d}", drives.get(f"{d}-{o}")) for o, d in zip(df.origin, df.dest)]
    df["drive_min"] = pd.to_numeric(df["drive_min"])
    return df


def _clean(v):
    if v is None: return None
    if isinstance(v, (float, np.floating)):
        if math.isnan(v): return None
        return int(v) if float(v).is_integer() else float(v)
    if isinstance(v, np.integer): return int(v)
    if isinstance(v, np.bool_): return bool(v)
    return v


def facts(row: dict) -> dict:
    f = {k: _clean(v) for k, v in row.items()}
    f["div_airports"] = [a for a in (f["div_airports"] or "").split(",") if a]
    return f


def record(f: dict, base: dict, featured: bool) -> dict:
    """The published form of a flight. `featured` gets more commentary."""
    pick = Picker(f["date"], "" if featured else f["id"])
    causes = [f[f"cause_{c}"] or 0 for c in ("carrier", "weather", "nas", "security", "late_aircraft")]
    r = {k: f.get(RENAME.get(k, k)) for k in FIELDS if k not in ("causes", "parts", "hist", "tl", "px", "deck")}
    r.update(
        misery=round(f["misery"], 3), pct=round(f["pct"], 3) if f["pct"] is not None else None,
        hist=baselines.percentile(base, f["misery"]),
        causes=causes if any(causes) else None,
        parts=[[k, round(p, 2)] for k, p in contributions({k: f[f"sev_{k}"] for k in COMPONENTS})],
        tl=timeline(f, pick) if f["ok"] else [],
        px=perspective(f, pick, 5 if featured else 3) if f["ok"] else [],
        deck=deck(f, pick) if f["ok"] else None)
    return {k: r[k] for k in FIELDS}


def status(r) -> str:
    if r["cancelled"]: return "CANCELLED"
    if r["diverted"]: return "DIVERTED" if r["div_reached"] else "STRANDED"
    late = r["arr_delay"]
    return "DELAYED" if late > 15 else "EARLY" if late <= -15 else "ON TIME"


def featured(df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    return df.sort_values(["misery", "id"], ascending=[False, True]).head(10), give(df)


def build_day(df: pd.DataFrame, cov: Coverage, base: dict, drives: dict, lookup: bool) -> dict:
    """Pure with respect to indexes: safe to run days in parallel. Issue numbers come later."""
    df = prepare(df, base, drives)
    date = df["date"].iloc[0]
    good = df[df["ok"]]
    top, awards = featured(good)
    wanted = list(dict.fromkeys(list(top["id"]) + [a["id"] for a in awards]))
    rows = {r["id"]: r for r in good[good["id"].isin(wanted)].to_dict("records")}
    done = df["arr_delay"].notna() & ~df["diverted"]
    report = {
        "date": date, "kind": cov.kind, "coverage": cov.dict(), "scoring": CONFIG["version"],
        "baseline": {"flights": base["flights"], "months": [base["months"][0], base["months"][-1]] if base["months"] else []},
        "stats": {
            "analyzed": int(len(df)), "ranked": int(len(good)),
            "airlines": int(df["airline"].nunique()),
            "airports": int(pd.concat([df["origin"], df["dest"]]).nunique()),
            "cancelled": int(df["cancelled"].sum()), "diverted": int(df["diverted"].sum()),
            "gate_returns": int(df["gate_return_min"].notna().sum()),
            "on_time_pct": round(100 * float((df.loc[done, "arr_delay"] < 15).sum()) / max(1, len(df)), 1),
            "median_misery": round(float(good["misery"].median()), 3)},
        "winner": top["id"].iloc[0],
        "hall": [[r["id"], date, r["origin"], r["dest"], _clean(r["arr_delay"]), status(r), round(r["misery"], 3)]
                 for r in top.to_dict("records")],
        "awards": [[a["key"], a["id"], a["metric"]] for a in awards],
        "flights": {i: record(facts(rows[i]), base, True) for i in wanted},
    }
    # Only the held flights that would have been published are worth a person's time.
    # publish() moves these out of the report.
    maybe, prizes = featured(df[rankable(df)])
    would = set(maybe["id"]) | {a["id"] for a in prizes}
    report["held"] = {r["id"]: r["held"] for r in df[(df["held"] != "") & df["id"].isin(would)].to_dict("records")}
    if lookup:
        out = DATA / "lookup" / date
        shutil.rmtree(out, ignore_errors=True)
        shards: dict[str, dict] = {}
        for r in df.to_dict("records"):
            rec = record(facts(r), base, False)
            shards.setdefault(f"{r['airline']}-{int(r['flight']) % SHARDS}", {})[r["id"]] = [rec[k] for k in FIELDS]
        for k, v in shards.items():
            dump(out / f"{k}.json", v)
    return report


def report_path(date: str) -> Path:
    y, m, d = date.split("-")
    return DATA / "reports" / y / m / f"{d}.json"


def publish(reports: list[dict]) -> None:
    """Sequential step: issue numbers, reports, and the small indexes the site navigates by."""
    ledger = Ledger(DATA / "indexes/issues.json")
    dates = {r[0]: r for r in _load(DATA / "indexes/dates.json", [])}
    halls: dict[str, dict] = {}
    review = _load(REVIEW, {})
    for r in sorted(reports, key=lambda r: r["date"]):
        date, w = r["date"], r["winner"]
        r["issue"] = ledger.issue(date, w)
        held = r.pop("held", {})
        review.pop(date, None)
        if held:
            review[date] = held
        dump(report_path(date), r)
        f = r["flights"][w]
        dates[date] = [date, r["issue"], w, f["arr_delay"], r["hall"][0][5], f["misery"],
                       r["stats"]["analyzed"], f["deck"]]
        month = date[:7]
        if month not in halls:
            halls[month] = _load(DATA / f"indexes/halls/{month}.json", {})
        halls[month][date] = r["hall"]
    ledger.save()
    REVIEW.parent.mkdir(parents=True, exist_ok=True)
    REVIEW.write_text(json.dumps(dict(sorted(review.items())), indent=1) + "\n")
    for month, h in halls.items():
        dump(DATA / f"indexes/halls/{month}.json", dict(sorted(h.items())))
    dump(DATA / "indexes/dates.json", [dates[d] for d in sorted(dates)])
    everything = [row for p in (DATA / "indexes/halls").glob("*.json") for h in json.loads(p.read_text()).values() for row in h]
    everything.sort(key=lambda x: (-x[6], x[1], x[0]))
    dump(DATA / "indexes/alltime.json", everything[:ALL_TIME])
    refresh_meta()


def refresh_meta() -> None:
    dates = [r[0] for r in _load(DATA / "indexes/dates.json", [])]
    lk = DATA / "lookup"
    days = sorted(p.name for p in lk.iterdir() if p.is_dir()) if lk.exists() else []
    current = _load(DATA / "live/current.json", None)
    suspects = _load(DATA / "indexes/suspects.json", {}).get("days", {})
    dump(DATA / "indexes/meta.json", {
        "suspects": max(suspects, default=None),        # newest day with only an estimate (suspects.py)
        "current": current["date"] if current else None,
        "first": dates[0] if dates else None, "latest": dates[-1] if dates else None,
        "lookup": days, "shards": SHARDS, "fields": FIELDS, "scoring": CONFIG})


def prune_lookup(keep_days: int) -> list[str]:
    """The lookup is the only part that grows quickly. Keep the newest days."""
    lk = DATA / "lookup"
    days = sorted(p.name for p in lk.iterdir() if p.is_dir()) if lk.exists() else []
    old = days[:-keep_days] if keep_days else days
    for d in old:
        shutil.rmtree(lk / d)
    refresh_meta()
    return old

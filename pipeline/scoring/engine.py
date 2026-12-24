"""The Misery Index. Pure functions of the normalised table; no I/O beyond config.

Components combine as independent chances of ruining the day:

    misery = 100 * (1 - product(1 - weight_i * severity_i))

which is bounded, has diminishing returns, and treats an unobserved component
as contributing nothing (factor 1) instead of being guessed.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

CONFIG = json.loads((Path(__file__).parent / "config.json").read_text())
COMPONENTS = ["delay", "ground", "gate_return", "diversion", "overnight", "revisions",
              "cancelled", "stranded"]


def _sat(x, scale):
    """0 at zero, 63% at `scale`, approaching 1. The diminishing-returns curve."""
    return 1 - np.exp(-np.clip(x, 0, None) / scale)


def rankable(df: pd.DataFrame) -> pd.Series:
    """Flights whose outcome is established well enough to comment on.

    A diverted flight with no landing on record may be a serious accident. It is
    counted, never ranked, never joked about.
    """
    unknown = df["diverted"] & ~df["div_reached"] & (df["div_airports"] == "")
    no_outcome = ~df["cancelled"] & ~df["diverted"] & df["arr_delay"].isna()
    return ~(unknown | no_outcome)


def night_minutes(sched_arr, arr, cfg):
    """Minutes of the unplanned interval sched_arr..arr that fall in the small hours."""
    total = np.zeros(len(sched_arr))
    for day in range(0, 5):
        lo, hi = day * 1440 + cfg["night_start"], day * 1440 + cfg["night_end"]
        total += np.clip(np.minimum(arr, hi) - np.maximum(sched_arr, lo), 0, None)
    return total


def severities(df: pd.DataFrame, typical_taxi: dict[str, float], cfg: dict = CONFIG) -> pd.DataFrame:
    """Severity per component, NaN where not observed or not applicable."""
    out = pd.DataFrame(index=df.index, columns=COMPONENTS, dtype=float)
    cancelled = df["cancelled"]
    stranded = df["diverted"] & ~df["div_reached"]
    flew = ~cancelled & ~stranded

    d = cfg["delay"]
    late = (df["arr_delay"] - d["grace_min"]).clip(lower=0)
    absolute = _sat(late, d["absolute_scale_min"])
    relative = _sat(late / df["sched_elapsed"].clip(lower=30), d["relative_scale"])
    out["delay"] = (d["absolute_share"] * absolute + (1 - d["absolute_share"]) * relative).where(flew)

    # Time shut in the aircraft without flying, above what is normal for that
    # airport. Gate-return stints and the final taxi-out are disjoint intervals.
    g = cfg["ground"]
    typical = df["origin"].map(typical_taxi).astype(float).fillna(g["default_typical_taxi"])
    confined = (df["taxi_out"] - typical).clip(lower=0).fillna(0) + df["gate_return_min"].fillna(0) \
        + df["div_ground"].fillna(0)
    seen = df["taxi_out"].notna() | df["gate_return_min"].notna()
    out["ground"] = _sat(confined, g["scale_min"]).where(seen & ~cancelled)

    r = cfg["gate_return"]
    several = df["gate_return_min"] > df["gate_return_longest"]
    out["gate_return"] = np.where(df["gate_return_min"].notna() & ~cancelled,
                                  np.where(several, r["several"], r["one"]), np.nan)

    v = cfg["diversion"]
    first_div = df["div_airports"].str.split(",").str[0]
    out["diversion"] = np.where(df["diverted"] & df["div_reached"],
                                np.where(first_div == df["origin"], v["back_to_origin"], v["elsewhere"]),
                                np.nan)

    o = cfg["overnight"]
    known = flew & df["arr"].notna()
    night = night_minutes(df["sched_arr"].fillna(0).to_numpy(), df["arr"].fillna(0).to_numpy(), o)
    late_enough = (df["arr_delay"] >= 60).to_numpy()
    out["overnight"] = np.where(known, np.clip(night / o["full_min"], 0, 1) * late_enough, np.nan)

    out["revisions"] = _sat(df["estimate_revisions"], cfg["revisions"]["scale"])

    c = cfg["cancelled"]
    left = df["first_dep"].notna() | df["dep"].notna() | df["gate_return_min"].notna()
    wait = _sat(df["gate_return_min"].fillna(0), c["wait_scale_min"])
    out["cancelled"] = np.where(
        cancelled, 1 - (1 - c["base"]) * (1 - c["left_gate"] * left) * (1 - c["wait_weight"] * wait), np.nan)
    out["stranded"] = np.where(stranded, cfg["stranded"]["base"], np.nan)
    return out


def weights(cfg: dict = CONFIG) -> dict[str, float]:
    return {k: 1.0 if k in ("cancelled", "stranded") else cfg[k]["weight"] for k in COMPONENTS}


def score(df: pd.DataFrame, typical_taxi: dict[str, float] | None = None,
          cfg: dict = CONFIG) -> tuple[pd.Series, pd.DataFrame]:
    """Unrounded index per flight, and the severities behind it."""
    sev = severities(df, typical_taxi or {}, cfg)
    w = weights(cfg)
    keep = np.ones(len(df))
    for k in COMPONENTS:
        keep *= 1 - w[k] * sev[k].fillna(0).to_numpy()
    return pd.Series(100 * (1 - keep), index=df.index, name="misery"), sev


def contributions(sev_row: dict, cfg: dict = CONFIG) -> list[tuple[str, float]]:
    """Split a flight's index into points that add up to it exactly.

    Uses each component's share of the log survival, so order does not matter.
    """
    w = weights(cfg)
    logs = {k: -np.log(max(1e-12, 1 - w[k] * v)) for k, v in sev_row.items()
            if v is not None and not np.isnan(v) and v > 0}
    total = sum(logs.values())
    if not total:
        return []
    index = 100 * (1 - np.exp(-total))
    return sorted(((k, float(index * v / total)) for k, v in logs.items()), key=lambda t: -t[1])


def rank(misery: pd.Series, eligible: pd.Series) -> pd.Series:
    """Competition ranking on unrounded scores; ineligible flights get NaN."""
    return misery.where(eligible).rank(method="min", ascending=False)

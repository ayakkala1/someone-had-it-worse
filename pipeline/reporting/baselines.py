"""Historical context: normal taxi-out per airport and the distribution of misery.

Frozen into data/reference/baselines.json so a report scores the same tomorrow
as it did today. Rebuild deliberately with `python -m pipeline baselines`.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from ..scoring.engine import CONFIG, rankable, score

PATH = Path("data/reference/baselines.json")


def build(months: list[pd.DataFrame], labels: list[str]) -> dict:
    taxi = pd.concat([m.loc[m["taxi_out"].notna(), ["origin", "taxi_out"]] for m in months])
    g = taxi.groupby("origin")["taxi_out"]
    typical = g.median()[g.size() >= 100].round(1).to_dict()
    scores = np.sort(np.concatenate([score(m, typical)[0][rankable(m)].to_numpy() for m in months]))
    # Upper-tail heavy grid: percentiles matter most where misery does.
    top = 1 - np.logspace(0, -6, 400)
    q = np.quantile(scores, top)
    return {"months": labels, "flights": int(len(scores)), "scoring_version": CONFIG["version"],
            "typical_taxi": typical, "p": [round(float(x), 7) for x in top],
            "misery": [round(float(x), 5) for x in q]}


def load(path: Path = PATH) -> dict:
    if not path.exists():
        return {"months": [], "flights": 0, "typical_taxi": {}, "p": [], "misery": []}
    return json.loads(path.read_text())


def percentile(base: dict, misery: float) -> float | None:
    """Share of historical flights with a lower index, 0..100."""
    if not base["misery"]:
        return None
    return round(100 * float(np.interp(misery, base["misery"], base["p"])), 4)

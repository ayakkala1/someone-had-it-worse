"""Daily superlatives. An award with no qualifying evidence is not given."""
from __future__ import annotations

import pandas as pd

from ..storytelling.engine import dur


def _best(df: pd.DataFrame, by, ascending=False):
    return None if df.empty else df.sort_values([by, "id"], ascending=[ascending, True]).iloc[0]


def give(df: pd.DataFrame) -> list[dict]:
    """`df` is one day of scored, rankable flights with id, drive_min and misery."""
    out = []

    def award(key, row, metric):
        if row is not None:
            out.append({"key": key, "id": row["id"], "metric": metric(row)})

    flew = df[~df["cancelled"] & ~df["diverted"] & df["arr_delay"].notna()]
    award("scenic_route", _best(df[(df["taxi_out"] >= 45) & ~df["cancelled"]], "taxi_out"),
          lambda r: f"{int(r.taxi_out)} min taxi")

    div = df[df["diverted"]]
    home = div["div_airports"].str.split(",").str[0] == div["origin"]
    award("boomerang", _best(div[home], "misery"), lambda r: f"{r.origin} to {r.origin}")

    rev = df[df["estimate_revisions"] >= 2]
    award("false_hope", _best(rev, "estimate_revisions"), lambda r: f"{int(r.estimate_revisions)} new estimates")

    # Arrived in the small hours, having been due before midnight.
    clock = flew["arr"] % 1440
    small = flew[(clock < 360) & (flew["arr"] // 1440 > flew["sched_arr"] // 1440) & (flew["arr_delay"] >= 120)]
    award("hotel", _best(small, "arr_delay"),
          lambda r: f"In at {int(r.arr % 1440) // 60:02d}:{int(r.arr % 1440) % 60:02d}")

    drive = flew[flew["drive_min"].notna()].copy()
    drive["times"] = (drive["sched_elapsed"] + drive["arr_delay"]) / drive["drive_min"]
    award("driven", _best(drive[drive["times"] > 1.1], "times"),
          lambda r: f"{dur(r.drive_min).replace(' hours', 'h').replace(' hour', 'h').replace(' minutes', 'm').replace(' minute', 'm')} by road")

    away = div[~home & div["div_reached"]]
    award("vacation", _best(away, "arr_delay"), lambda r: f"via {r.div_airports.split(',')[0]}")

    gone = df[df["cancelled"] & (df["gate_return_min"] >= 20)]
    award("betrayal", _best(gone, "gate_return_min"), lambda r: f"{int(r.gate_return_min)} min, then no")

    stuck = df[df["gate_return_longest"] >= 30]
    award("nowhere_fast", _best(stuck, "gate_return_longest"),
          lambda r: f"{int(r.gate_return_longest)} min off gate")

    award("lucky", _best(flew[flew["arr_delay"] <= -20], "arr_delay", ascending=True),
          lambda r: f"{int(-r.arr_delay)} min early")
    return out

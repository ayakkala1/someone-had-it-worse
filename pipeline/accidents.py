"""Hold back flights that may have been accidents, before anything jokes about them.

BTS has no accident flag, but it does have tail numbers. A damaged aircraft
stops flying; after an ordinary bad day it is back at work tomorrow. So a flight
is held when its aircraft then goes quiet, sooner if the flight also went wrong.

This is a reason for silence, not a finding. Most held flights are only routine
maintenance, or an aircraft moved to international routes BTS does not list.
"""
from __future__ import annotations

import pandas as pd

NEEDS = ["date", "airline", "flight", "tail", "sched_dep", "dep", "first_dep", "cancelled", "diverted", "gate_return_min"]
QUIET_AFTER_TROUBLE = 3     # days, after a diversion or a return to the gate
QUIET = 7                   # days, after any other flight


def _clock(df: pd.DataFrame) -> pd.Series:
    """Departure in minutes on one continuous scale. Local clocks: good to a few hours."""
    day = (pd.to_datetime(df["date"]) - pd.Timestamp("2000-01-01")).dt.days
    return day * 1440 + df["dep"].fillna(df["first_dep"]).fillna(df["sched_dep"])


def hold(df: pd.DataFrame, after: pd.DataFrame | None = None) -> pd.Series:
    """Why each flight is held, or "" if it is not.

    `df` must span many days, since the evidence is what the aircraft did next.
    `after` is the following month, when published; without it a troubled flight
    whose aircraft has not been seen again is held until that month arrives.
    """
    parts = [df] if after is None else [df, after]
    every = pd.concat([p[NEEDS] for p in parts], ignore_index=True)
    t = _clock(every)
    end = (t.max() // 1440 + 1) * 1440
    flew = ~every["cancelled"] & every["dep"].notna()

    # The next time each aircraft flew, looking past flights that were cancelled.
    s = pd.DataFrame({"tail": every["tail"], "t": t, "flew": t.where(flew)}).sort_values(["tail", "t"], kind="stable")
    s["next"] = s.groupby("tail")["flew"].shift(-1)
    seen = s.groupby("tail")["next"].bfill().reindex(every.index)
    n = len(df)
    every, t, seen, flew = every.iloc[:n], t.iloc[:n], seen.iloc[:n], flew.iloc[:n]

    quiet = (seen.fillna(end) - t) / 1440
    trouble = every["diverted"] | every["gate_return_min"].notna() | (every["cancelled"] & every["first_dep"].notna())
    named = every["tail"] != ""
    long = named & (flew | trouble) & (quiet >= QUIET_AFTER_TROUBLE) & (trouble | (quiet >= QUIET))
    unsure = trouble & (~named | seen.isna()) & ~long

    why = pd.Series("", index=every.index)
    why[unsure] = "went wrong, and the aircraft has not been seen since"
    why[unsure & ~named] = "went wrong, and the aircraft is not identified"
    why[long] = [f"aircraft did not fly again for {'at least ' if gone else ''}{int(q)} days"
                 for q, gone in zip(quiet[long], seen[long].isna())]

    # The accident flight's other legs, and the cancellations it caused, are no
    # funnier. BTS sometimes omits the accident itself, leaving only these.
    for keys, also in ((["date", "airline", "flight"], True), (["date", "tail"], every["cancelled"] & named)):
        key = pd.MultiIndex.from_frame(every[keys])
        near = key.isin(key[long]) & (why == "") & also
        why[near] = "same flight number or aircraft as a held flight that day"
    return pd.Series(why.to_numpy(), index=df.index)

"""The normalised flight table every provider must produce.

Clock columns are minutes since local midnight of the *flight date*, in the
local time of the airport where the event happened. 1500 therefore means 01:00
the following day. Missing observations are NaN, never zero and never a guess.
"""
from __future__ import annotations

import pandas as pd

TEXT = ["date", "airline", "operator", "origin", "dest", "origin_city", "dest_city",
        "cancel_code", "tail",
        "held"]                 # why this flight is kept out of the jokes, if it is (accidents.py)
NUMBER = [
    "flight",
    "sched_dep", "dep", "wheels_off", "wheels_on", "arr", "sched_arr",
    "first_dep",            # first gate departure when the aircraft came back to the gate
    "dep_delay", "arr_delay", "taxi_out", "taxi_in", "air",
    "sched_elapsed", "distance",
    "gate_return_min",      # total time away from the gate on attempts that never took off
    "gate_return_longest",
    "div_landings", "div_ground",
    "div_on", "div_off",    # bare local clocks at the first diversion airport
    "cause_carrier", "cause_weather", "cause_nas", "cause_security", "cause_late_aircraft",
    "estimate_revisions",   # departure-estimate changes; most sources cannot see these
]
FLAG = ["cancelled", "diverted", "div_reached"]
LISTS = ["div_airports"]    # comma-separated airport codes, in order
COLUMNS = TEXT + NUMBER + FLAG + LISTS


def conform(df: pd.DataFrame) -> pd.DataFrame:
    """Add absent columns as explicit missing values and enforce column types."""
    out = df.copy()
    for c in TEXT + LISTS:
        out[c] = out[c].fillna("").astype(str) if c in out else ""
    for c in NUMBER:
        out[c] = pd.to_numeric(out[c], errors="coerce") if c in out else float("nan")
    for c in FLAG:
        out[c] = out[c].map(lambda v: v is True or v == 1).astype(bool) if c in out else False
    return out[COLUMNS].reset_index(drop=True)


def flight_id(airline: str, flight, origin: str, dest: str) -> str:
    return f"{airline}{int(flight)}-{origin}-{dest}"

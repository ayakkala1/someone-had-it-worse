"""Demonstration data. Always labelled, never mixed with real reports."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from ..schema import conform
from .base import Coverage, FlightProvider


class FixtureProvider(FlightProvider):
    name = "fixture"

    def __init__(self, path: str | Path = "data/fixtures/demo.json"):
        self.doc = json.loads(Path(path).read_text())

    def coverage(self) -> Coverage:
        return Coverage(source="Demonstration data", source_url="", kind="demonstration",
                        population=self.doc["population"], unobserved=[])

    def flights(self, date: str) -> pd.DataFrame:
        df = pd.DataFrame(self.doc["flights"])
        df["date"] = self.doc["date"]
        s, e, tz = df["sched_dep"], df["sched_elapsed"], df["tz"].fillna(0)
        df["sched_arr"] = s + e + tz
        df["dep"] = s + df["dep_delay"]
        df["wheels_off"] = df["dep"] + df["taxi_out"]
        df["wheels_on"] = df["wheels_off"] + df["air"] + tz
        df["arr"] = df["wheels_on"] + df["taxi_in"]
        df["arr_delay"] = df["arr"] - df["sched_arr"]
        return conform(df)

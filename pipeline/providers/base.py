"""Provider contract. Swap a source by implementing this; nothing downstream changes."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field

import pandas as pd


@dataclass
class Coverage:
    """What population the provider can honestly claim to have looked at."""
    source: str
    source_url: str
    kind: str               # "historical" | "completed" | "live" | "demonstration"
    population: str         # plain-English description, printed on every report
    unobserved: list[str] = field(default_factory=list)

    def dict(self) -> dict:
        return asdict(self)


class ProviderUnavailable(RuntimeError):
    """The source cannot supply this date. Never answered with another date's data."""


class FlightProvider(ABC):
    name: str

    @abstractmethod
    def coverage(self) -> Coverage: ...

    @abstractmethod
    def flights(self, date: str) -> pd.DataFrame:
        """All flights for one local departure date, in pipeline.schema form."""

"""Permanent issue numbers for daily winners.

A number, once issued, belongs to that date forever. Backfilled dates take the
next free number instead of renumbering the collection. No. 001 belongs to
the flight that started all this. It is a story of its own, not a daily winner.
"""
from __future__ import annotations

import json
from pathlib import Path

PATH = Path("data/indexes/issues.json")
RESERVED = {"1": {"date": "2026-12-21", "id": "AS11-SEA-SJC",
                  "note": "The flight that started it. Kept as its own story, never issued to a daily winner."}}


class Ledger:
    def __init__(self, path: Path = PATH):
        self.path = Path(path)
        data = json.loads(self.path.read_text()) if self.path.exists() else {}
        self.reserved = data.get("reserved", RESERVED)
        self.issued = data.get("issued", {})       # date -> {"no", "id", "revised"?}

    def issue(self, date: str, flight: str) -> int:
        got = self.issued.get(date)
        if got:
            if got["id"] != flight:     # source data was corrected after issue
                got.setdefault("revised", []).append(got["id"])
                got["id"] = flight
            return got["no"]
        no = 1 + max([int(n) for n in self.reserved] + [i["no"] for i in self.issued.values()], default=0)
        self.issued[date] = {"no": no, "id": flight}
        return no

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"reserved": self.reserved,
                                         "issued": dict(sorted(self.issued.items()))}, indent=1))

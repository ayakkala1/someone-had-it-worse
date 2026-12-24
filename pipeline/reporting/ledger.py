"""Permanent issue numbers for daily winners.

A number, once issued, belongs to that date forever. Backfilled dates take the
next free number instead of renumbering the collection. No. 001 is reserved for
the flight that started all this.
"""
from __future__ import annotations

import json
from pathlib import Path

PATH = Path("data/indexes/issues.json")
RESERVED = {"1": {"date": "2026-12-21", "id": "AS11-SEA-SJC",
                  "note": "Reserved. Awaiting publication of December 2026 by BTS."}}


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
        for no, r in self.reserved.items():
            if r["date"] == date and r["id"] == flight:
                self.issued[date] = {"no": int(no), "id": flight}
                return int(no)
        no = 1 + max([int(n) for n in self.reserved] + [i["no"] for i in self.issued.values()], default=0)
        self.issued[date] = {"no": no, "id": flight}
        return no

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"reserved": self.reserved,
                                         "issued": dict(sorted(self.issued.items()))}, indent=1))

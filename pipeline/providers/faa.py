"""FAA National Airspace System status: free, public, no key.

Airport conditions only. It says nothing about individual flights, so the site
shows it as a labelled live strip and never feeds it to the Misery Index.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests

URL = "https://nasstatus.faa.gov/api/airport-status-information"


def _t(node, tag):
    v = node.findtext(tag)
    return v.strip() if v else None


def parse(xml: str) -> dict:
    # The feed is small and schema-stable; refuse entity tricks outright.
    if "<!ENTITY" in xml:
        raise ValueError("unexpected entity declaration")
    root = ET.fromstring(xml)
    rows = []
    for g in root.iter("Ground_Delay"):
        rows.append({"airport": _t(g, "ARPT"), "type": "GROUND DELAY", "reason": _t(g, "Reason"), "detail": f"avg {_t(g, 'Avg')}"})
    for p in root.iter("Program"):
        rows.append({"airport": _t(p, "ARPT"), "type": "GROUND STOP", "reason": _t(p, "Reason"), "detail": f"until {_t(p, 'End_Time')}"})
    for d in root.iter("Delay"):
        for ad in d.iter("Arrival_Departure"):
            rows.append({"airport": _t(d, "ARPT"), "type": f"{ad.get('Type', '').upper()} DELAY".strip(),
                         "reason": _t(d, "Reason"), "detail": f"{_t(ad, 'Min')} to {_t(ad, 'Max')}"})
    for a in root.iter("Airport"):
        reason = _t(a, "Reason") or ""
        # Many "closures" are notices for one aircraft class, not the airport.
        if re.search(r"AD AP CLSD(?! TO| EXC)", reason) and " DLY " not in reason:
            rows.append({"airport": _t(a, "ARPT"), "type": "CLOSED", "reason": "airport closure notice", "detail": f"reopens {_t(a, 'Reopen')}"})
    return {"source": "FAA National Airspace System Status", "source_url": "https://nasstatus.faa.gov/",
            "kind": "live", "observed": root.findtext("Update_Time"),
            "fetched": datetime.now(timezone.utc).isoformat(timespec="seconds"), "rows": rows}


def fetch() -> dict:
    r = requests.get(URL, timeout=30)
    r.raise_for_status()
    return parse(r.text)

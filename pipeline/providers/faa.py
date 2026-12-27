"""Two free public FAA pages, no key: airport status, and statements on incidents.

The status feed says nothing about individual flights, so the site
shows it as a labelled live strip and never feeds it to the Misery Index.
Incident statements only keep flights off the estimated days (suspects.py).
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests

from .base import ProviderUnavailable

URL = "https://nasstatus.faa.gov/api/airport-status-information"
STATEMENTS = "https://www.faa.gov/newsroom/statements/accident_incidents"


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


def parse_statements(html: str) -> dict[str, set[int]]:
    """Date -> every flight number the FAA names under it. Airlines are ignored: it names regional flights
    in too many ways, and holding a namesake costs nothing."""
    parts = re.split(r"<h\d[^>]*>\s*([A-Z][a-z]+ \d{1,2}, 20\d\d)\s*</h\d>", html)
    out: dict[str, set[int]] = {}
    for when, body in zip(parts[1::2], parts[2::2]):
        text = re.sub(r"&nbsp;|<[^>]+>|\s+", " ", body)
        out.setdefault(datetime.strptime(when, "%B %d, %Y").date().isoformat(), set()).update(
            int(n) for n in re.findall(r"\b[Ff]lights?\s+(\d{1,4})\b", text))
    return out


def statements() -> dict[str, set[int]]:
    try:
        r = requests.get(STATEMENTS, timeout=60)
        r.raise_for_status()
    except requests.RequestException as e:
        raise ProviderUnavailable(f"the FAA incident statements could not be read ({type(e).__name__})") from e
    got = parse_statements(r.text)
    if not any(got.values()):
        raise ProviderUnavailable("the FAA incident statements have changed: no flights found")
    return got

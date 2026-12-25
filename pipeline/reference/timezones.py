"""IANA timezone for each US airport we list, from its state plus the places where a state is split."""
from __future__ import annotations

STATE = {
    "Eastern": "CT DC DE FL GA IN KY MA MD ME MI NC NH NJ NY OH PA RI SC VA VT WV",
    "Central": "AL AR IA IL KS LA MN MO MS ND NE OK SD TN TX WI",
    "Mountain": "CO ID MT NM UT WY", "Pacific": "CA NV OR WA", "Alaska": "AK", "Hawaii": "HI"}
ZONE = {"Eastern": "America/New_York", "Central": "America/Chicago", "Mountain": "America/Denver",
        "Pacific": "America/Los_Angeles", "Alaska": "America/Anchorage", "Hawaii": "Pacific/Honolulu"}
BY_STATE = {s: ZONE[z] for z, states in STATE.items() for s in states.split()} | {
    "AZ": "America/Phoenix", "PR": "America/Puerto_Rico", "VI": "America/Puerto_Rico",
    "TT": "Pacific/Guam", "GU": "Pacific/Guam", "AS": "Pacific/Pago_Pago"}
SPLIT = {
    **dict.fromkeys(["PNS", "VPS", "ECP", "EVV", "OWB", "PAH", "BWG", "GYY", "IMT", "MNM"], "America/Chicago"),
    **dict.fromkeys(["TYS", "CHA", "TRI"], "America/New_York"),
    **dict.fromkeys(["ELP", "RAP", "BFF", "LBF", "GCK", "DIK", "CDR"], "America/Denver"),
    "PPG": "Pacific/Pago_Pago", "LWS": "America/Los_Angeles", "LBF": "America/Chicago", "GCK": "America/Chicago", "ADK": "America/Adak"}

FOREIGN = {"YEG", "YVR", "YWG", "YXY"}      # listed as "Vancouver, CA": Canada, not California


def zone(code: str, city: str) -> str | None:
    """`city` is the airports.json form, "Allentown/Bethlehem/Easton, PA"."""
    if code in FOREIGN:
        return None
    return SPLIT.get(code) or BY_STATE.get(city.rsplit(", ", 1)[-1].strip())

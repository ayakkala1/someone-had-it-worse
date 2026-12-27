import gzip
import io
import json
import tarfile
from datetime import datetime, timezone

import pytest

from pipeline import diversions as dv
from pipeline.providers import adsblol
from pipeline.providers.base import ProviderUnavailable
from pipeline.reference.timezones import zone

AIR = json.loads(open("data/reference/airports.json").read())
DAY = "2026-12-21"
CLOCK = dv.Clock(AIR)


def ts(clock, day=DAY):
    """UTC."""
    return datetime.fromisoformat(f"{day}T{clock}").replace(tzinfo=timezone.utc).timestamp()


def leg(cs, o, d, off, on, day=DAY, hex="a", **k):
    return {"hex": hex, "cs": cs, "off": ts(off, day), "on": ts(on, day), "o": o, "d": d, "gap": 20, "top": 30000, "alarm": False} | k


FOREIGN = {"BDA", "NAS", "PUJ", "YEG", "YVR", "YWG", "YXY"}
ROUTES = {("ASA11", "SEA"): "SJC"}
DIVERTED = leg("ASA11", "SEA", "OAK", "18:00", "20:00")
ONWARD = leg("ASA11", "OAK", "SJC", "21:00", "21:20")


def find(*legs, routes=ROUTES, **k):
    return dv.find({"a": list(legs)}, routes, CLOCK, DAY, **k)


def test_a_flight_that_lands_elsewhere_then_continues_is_listed():
    assert find(DIVERTED, ONWARD) == [{"al": "AS", "fl": 11, "o": "SEA", "to": "SJC", "at": "OAK",
                                       "off": 600, "landed": 720, "onward_off": 780, "onward_on": 800}]


def test_a_return_is_listed_once_the_aircraft_has_flown_again():
    back = leg("ASA11", "SEA", "SEA", "18:00", "19:00")
    assert find(back) == []
    assert find(back, leg("ASA200", "SEA", "PDX", "23:00", "23:40"))[0]["onward_off"] is None
    assert find(back, leg("N123", "SEA", "PDX", "23:00", "23:40")) == []      # not an airline flight


@pytest.mark.parametrize("legs", [
    [DIVERTED],                                                         # has not flown since
    [DIVERTED, leg("ASA11", "OAK", "LAX", "21:00", "22:00")],           # went somewhere else instead
    [DIVERTED, leg("ASA11", "SFO", "SJC", "21:00", "21:20")],           # left from an airport it never reached
    [DIVERTED | {"alarm": True}, ONWARD], [DIVERTED, ONWARD | {"alarm": True}],
    [DIVERTED | {"gap": 700}, ONWARD],                                  # may have landed out of sight
    [DIVERTED | {"on": DIVERTED["off"]}, ONWARD],                       # a zero-minute flight is a glitch
    [DIVERTED, ONWARD | {"off": DIVERTED["on"] + 60}],
    [DIVERTED | {"d": "SJC"}, ONWARD]])
def test_anything_doubtful_is_left_out(legs):
    assert find(*legs) == []


def test_a_parked_aircraft_that_seems_to_fly_has_not_returned():
    later = leg("ASA200", "SEA", "PDX", "23:00", "23:40")
    back = leg("ASA11", "SEA", "SEA", "18:00", "19:00")
    assert len(find(back, later)) == 1
    assert find(back | {"top": 700}, later) == []
    assert find(back | {"on": back["off"] + 780}, later) == []
    assert find(back, leg("ASA11", "SEA", "SEA", "20:00", "21:00"), later) == []     # twice in a day
    again = [leg("ASA11", "SEA", "OAK", "20:00", "21:30"), leg("ASA11", "OAK", "SJC", "22:30", "22:50")]
    assert [f["at"] for f in find(back, *again)] == ["SEA", "OAK"]      # came back, then diverted


def test_unknown_routes_other_days_and_listed_flights_are_left_out():
    assert find(DIVERTED, ONWARD, routes={}) == []
    assert find(DIVERTED, ONWARD, excluded={"AS11-SEA-SJC"}) == []
    assert find(*[x | {"off": x["off"] + 86400, "on": x["on"] + 86400} for x in (DIVERTED, ONWARD)]) == []


def test_a_usual_destination_needs_two_other_days_that_agree():
    def routes(*ds):
        return dv.usual({"a": [leg("ASA11", "SEA", d, "18:00", "20:00", f"2026-12-{18 + i}") for i, d in enumerate(ds)]}, CLOCK, DAY)
    assert routes("SJC", "SJC") == ROUTES
    assert routes("SJC") == {} and routes("SJC", "OAK", "SJC") == {}
    assert dv.usual({"a": [DIVERTED, DIVERTED]}, CLOCK, DAY) == {}      # the day itself is no evidence


def test_a_flight_cut_by_midnight_is_rejoined():
    nxt = "2026-12-22"
    got = dv.join({DAY: [leg("ASA11", "SEA", None, "22:30", "23:59")], nxt: [leg("ASA11", None, "SJC", "00:01", "00:40", nxt), leg("ASA12", "SJC", "SEA", "02:00", "04:00", nxt)]})
    assert [(x["cs"], x["o"], x["d"]) for x in got["a"]] == [("ASA11", "SEA", "SJC"), ("ASA12", "SJC", "SEA")]


class Fake:
    def __init__(self, days, ready): self.days, self.ready, self.asked = days, set(ready), []
    def have(self, d): return d in self.ready
    def prune(self, keep): self.kept = keep
    def day(self, d):
        self.asked.append(d)
        return [dict(x) for x in self.days.get(d, [])]


def test_nothing_is_published_without_a_full_week_of_routes():
    week = [dv.shift(DAY, -n) for n in range(1, 8)]
    days = {d: [leg("ASA11", "SEA", "SJC", "18:00", "20:00", d)] for d in week} | {DAY: [DIVERTED, ONWARD]}
    t = Fake(days, week[:3])
    with pytest.raises(ProviderUnavailable, match="5 of 7"):
        dv.build(t, DAY, fetch=2)
    assert len(t.asked) == 7        # the two required days, three ready, two fetched
    r = dv.build(Fake(days, week), DAY, fetch=0)
    assert [f["at"] for f in r["flights"]] == ["OAK"] and r["checked"] == 1


# --- reading tracks ---------------------------------------------------------

def trace(points, cs="ASA11", **info):
    return {"icao": "a", "timestamp": ts("00:00"), "trace": [[t, la, lo, alt, 200, 0, 0, 0, {"flight": cs + "  "} | info] for t, la, lo, alt in points]}


def climb(t0, a, b, n=20):
    (la, lo), (lb, lp) = AIR[a][:2], AIR[b][:2]
    return [(t0 + i * 60, la + (lb - la) * i / n, lo + (lp - lo) * i / n, 2000 if i in (0, n) else 20000) for i in range(n + 1)]


def test_legs_are_split_on_the_ground_and_named_by_airport():
    flown = climb(0, "SEA", "OAK") + [(1300, *AIR["OAK"][:2], "ground")] + climb(5000, "OAK", "SJC")
    got = [dict(zip(adsblol.LEG, x)) for x in adsblol.legs(trace(flown))]
    assert [(x["cs"], x["o"], x["d"], x["alarm"]) for x in got] == [("ASA11", "SEA", "OAK", False), ("ASA11", "OAK", "SJC", False)]


def test_a_track_that_ends_high_up_reached_no_airport():
    assert adsblol.legs(trace(climb(0, "SEA", "OAK")[:-1]))[0][5] is None


@pytest.mark.parametrize("info", [{"squawk": "7700"}, {"emergency": "lifeguard"}])
def test_emergency_signals_are_noticed(info):
    assert adsblol.legs(trace(climb(0, "SEA", "OAK"), **info))[0][-1] is True


def test_a_release_cut_into_pieces_reads_as_one(tmp_path):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        for n, cs in enumerate(["ASA11", "N123AB", "DAL5", "UAL1"]):
            raw = gzip.compress(json.dumps(trace(climb(0, "SEA", "OAK"), cs)).encode())
            if cs == "UAL1":        # damaged before it was posted
                raw = raw[:10] + b"\xff" * 60 + raw[70:]
            m = tarfile.TarInfo(f"./traces/0{n}/trace_full_a{n}.json")
            m.size = len(raw)
            t.addfile(m, io.BytesIO(raw))
    whole, cut = buf.getvalue(), 700
    parts = [tmp_path / "aa", tmp_path / "ab"]
    parts[0].write_bytes(whole[:cut]); parts[1].write_bytes(whole[cut:])
    assert sorted(x[1] for x in adsblol.extract(parts, 1)) == ["ASA11", "DAL5"]


def test_a_day_not_posted_yet_is_unavailable(monkeypatch, tmp_path):
    monkeypatch.setattr(adsblol.requests, "get", lambda *a, **k: type("R", (), {"status_code": 404})())
    with pytest.raises(ProviderUnavailable):
        adsblol.Tracks(tmp_path).day(DAY)


def test_every_us_airport_has_a_timezone():
    assert {c for c, a in AIR.items() if not zone(c, a[3])} == FOREIGN
    # American Samoa shares a state code with Guam in BTS, an ocean and a date away.
    assert zone("PPG", AIR["PPG"][3]) == "Pacific/Pago_Pago"


def test_a_thin_day_is_filled_from_the_second_copy(tmp_path, monkeypatch):
    row = lambda hex, off, on, gap=20: [hex, "ASA11", off, on, "SEA", "SJC", gap, 30000, False]  # noqa: E731
    main, spare = [row("a", 100, 200)], [row("a", 101, 200), row("a", 300, 400), row("b", 100, 200), row("c", 0, 90000, adsblol.BLIND)]
    want = [main[0], spare[1], spare[2]]
    assert adsblol.merge(main, spare) == want
    tracks = adsblol.Tracks(tmp_path)
    monkeypatch.setattr(tracks, "_fetch", lambda day, copy="prod": {"prod": main, "staging": spare}[copy])
    assert len(tracks.day(DAY)) == 3
    monkeypatch.setattr(adsblol, "thin", lambda rows: False)
    assert len(tracks.day("2026-12-20")) == 1


def test_a_flight_cut_short_in_one_copy_is_taken_whole_from_the_other():
    row = lambda off, on, d: ["a", "ASA11", off, on, "SEA", d, 20, 30000, False]  # noqa: E731
    assert adsblol.merge([row(100, 150, None)], [row(101, 200, "SJC"), row(300, 350, None)]) == [row(101, 200, "SJC"), row(300, 350, None)]


def test_a_day_with_a_dead_hour_is_thin(monkeypatch):
    monkeypatch.setattr(adsblol, "THIN", 1)
    monkeypatch.setattr(adsblol, "HOURLY", 1)
    rows = [["a", "ASA11", h * 3600, 0, None, None, 0, 0, False] for h in range(24)]
    assert not adsblol.thin(rows) and adsblol.thin(rows[:-1]) and not adsblol.thin(rows[:5] + rows[6:])

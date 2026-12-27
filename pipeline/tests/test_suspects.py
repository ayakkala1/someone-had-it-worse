import json
from datetime import datetime, timezone

import pandas as pd
import pytest

from pipeline import suspects as s
from pipeline.diversions import Clock, shift
from pipeline.providers import faa, weather
from pipeline.providers.base import ProviderUnavailable
from pipeline.reference.tails import tail

AIR = json.loads(open("data/reference/airports.json").read())
CLOCK = Clock(AIR)
DAY = "2026-12-10"
CASE = {"cs": "ASA11", "o": "SEA", "d": "SJC", "off": "18:00", "on": "20:00"}      # 10:00 to 12:00 in Seattle


def ts(day, clock):
    return datetime.fromisoformat(f"{day}T{clock}").replace(tzinfo=timezone.utc).timestamp()


def leg(day=DAY, end=None, hex="a00001", **k):
    x = CASE | k
    return {"hex": hex, "gap": 20, "top": 30000, "alarm": False} | x | {"off": ts(day, x["off"]), "on": ts(end or day, x["on"])}


def week(skip=()):
    """The flight on time, on a different aircraft each day, for a week either side."""
    return {f"w{n}": [leg(shift(DAY, n), hex=f"w{n}")] for n in range(-7, 8) if n and n not in skip}


def run(*legs, others=None, date=DAY):
    planes = dict(others if others is not None else week())
    for x in legs:
        planes.setdefault(x["hex"], []).append(x)
    for v in planes.values():
        v.sort(key=lambda x: x["off"])
    return s.estimate(s.trips(planes, CLOCK, AIR), date), planes


def one(*legs, **k):
    df, _ = run(*legs, **k)
    return df.iloc[0].to_dict() if len(df) else None


def test_lateness_is_measured_from_the_usual_landing():
    r = one(leg(off="23:00", on="00:59", end=shift(DAY, 1)))
    assert (r["late"], r["usual_off"], r["usual_on"], r["at"]) == (299, 600, 720, None)
    assert r["est"] > one(leg(off="19:00", on="21:00"))["est"]


def test_a_flight_that_left_the_next_day_is_not_taken_for_the_next_days_flight():
    tomorrow = shift(DAY, 1)
    r = one(leg(tomorrow, off="13:00", on="15:00"))
    assert r["late"] == 19 * 60
    assert one() is None        # only tomorrow's own flight flew: today's may have been cancelled


def test_a_diversion_counts_the_time_on_the_ground_and_ends_at_the_real_destination():
    r = one(leg(d="PDX", on="19:00"), leg(o="PDX", off="22:00", on="23:30"))
    assert (r["d"], r["at"], r["ground"], r["late"]) == ("SJC", "PDX", 180, 210)


@pytest.mark.parametrize("onward", [
    dict(o="OAK", off="22:00", on="22:30"),                             # next door: passengers went by road
    dict(o="PDX", off="22:00", on="23:30", cs="ASA500")])               # another flight, which goes there every day
def test_an_aircrafts_next_flight_is_not_always_the_passengers(onward):
    others = week()
    for n in range(-7, 8):
        others[f"x{n}"] = [leg(shift(DAY, n), hex=f"x{n}", cs="ASA500", o="PDX")]
    df, _ = run(leg(d=onward["o"], on="19:00"), leg(**onward), others=others)
    assert df[df["cs"] == "ASA11"].empty


def test_a_new_timetable_is_not_a_delay():
    others = week(skip=(1, 2)) | {f"w{n}": [leg(shift(DAY, n), hex=f"w{n}", off="21:00", on="23:00")] for n in (1, 2)}
    assert one(leg(off="21:00", on="23:00"), others=others)["moved"]
    assert not one(leg(off="21:00", on="23:00"))["moved"]


def test_flights_without_a_steady_time_are_not_compared():
    others = {f"w{n}": [leg(shift(DAY, n), hex=f"w{n}", off=f"{15 + n % 5}:00", on=f"{17 + n % 5}:00")] for n in range(-7, 8) if n}
    assert one(leg(off="21:00", on="23:00"), others=others) is None
    assert one(leg(cs="ASA7001")) is None


class Sky:
    """Weather that is always the same, and remembers what it was asked."""
    def __init__(self, bad): self.answer, self.asked = bad, []
    def bad(self, *a): self.asked.append(a); return self.answer


def why(*legs, listed=(), cases=None, after=9, sky=None):
    df, planes = run(*legs)
    row = {k: None if isinstance(v, float) and pd.isna(v) else v for k, v in df.iloc[0].to_dict().items()}
    return s.hold(row, planes, ts(shift(DAY, after), "00:00"), set(listed), cases or {}, sky or Sky(True))


LATE = leg(off="23:00", on="23:59")
NEXT = leg(shift(DAY, 1), cs="ASA200", d="PDX")
BACK = leg(d="SEA", on="18:40", hex="a00002")


def test_flights_that_may_have_been_accidents_are_held():
    assert why(LATE, NEXT) == ""
    assert why(LATE) == "aircraft did not fly again for at least 8 days"
    assert why(LATE, after=5) == "aircraft did not fly again for at least 4 days"
    assert why(LATE, after=3) == ""       # too soon to say
    assert why(LATE, leg(shift(DAY, 5), cs="ASA200", d="PDX")) == ""
    assert why(LATE, NEXT, listed=["AS11-SEA-SJC"]) == why(LATE, NEXT, listed=["ZZ11-SEA-SJC-2"]) == "listed in exclusions.json"
    assert why(LATE, NEXT, listed=["AS111-SEA-SJC"]) == ""
    assert why(LATE | {"alarm": True}, NEXT) == "signalled an emergency"
    assert why(LATE, NEXT, cases={"N1": {"DCA27LA001"}}) == "aircraft is in NTSB case DCA27LA001"


def test_an_empty_flight_to_the_hangar_is_not_flying_again():
    for ferry in ("ASA9795", "N1"):
        assert why(LATE, NEXT | {"cs": ferry}) == "aircraft did not fly again for at least 8 days"
    assert why(LATE, NEXT | {"d": "SEA"}) == "aircraft did not fly again for at least 8 days"      # a test flight
    assert why(LATE, NEXT | {"cs": "SKW420W"}) == ""


def test_the_aircraft_that_turned_back_is_checked_too():
    again = leg(shift(DAY, 1), cs="ASA200", d="PDX", hex="a00002")
    assert why(BACK, LATE, NEXT, again) == ""
    assert why(BACK, LATE, NEXT) == "aircraft did not fly again for at least 8 days"
    assert why(BACK, LATE, NEXT, after=2) == "went wrong, and the aircraft has not been seen since"
    assert why(BACK | {"top": 3000}, LATE, NEXT) == "aircraft did not fly again for at least 8 days"     # low: unreported, still checked
    assert why(BACK | {"alarm": True}, LATE, NEXT, again) == "signalled an emergency"


def test_a_diversion_that_weather_does_not_explain_is_held():
    again = leg(shift(DAY, 1), cs="ASA200", d="PDX", hex="a00002")
    fine, unknown = "did not get there, and the weather there was fine", "did not get there, and there is no weather record to say why"
    assert why(BACK, LATE, NEXT, again, sky=(sky := Sky(True))) == ""
    assert sky.asked == [("SJC", ts(DAY, "20:00"))]       # when the first try was due, not the second
    assert why(BACK, LATE, NEXT, again, sky=Sky(False)) == fine
    assert why(BACK, LATE, NEXT, again, sky=Sky(None)) == unknown
    assert why(BACK | {"top": 3000}, LATE, NEXT, again, sky=Sky(False)) == fine      # unreported, still checked
    assert why(LATE, NEXT, sky=(sky := Sky(False))) == "" and not sky.asked          # late, but it got there


METARS = """station,valid,vsby,gust,skyc1,skyl1,skyc2,skyl2,skyc3,skyl3,wxcodes
SJC,2026-12-10 18:53,10.00,,FEW,400.00,OVC,5000.00,,,-RA
SJC,2026-12-10 19:53,{}
SJC,2026-12-10 22:53,0.25,45.00,VV,100.00,,,,,+TSRA FG
"""


@pytest.mark.parametrize("row, bad", [
    ("10.00,,CLR,,,,,,", False), ("3.00,29.00,FEW,300.00,BKN,1000.00,,,-RA BR", False), ("2.50,,CLR,,,,,,BR", True),
    ("10.00,,BKN,900.00,,,,,", True), ("10.00,30.00,CLR,,,,,,", True), ("10.00,,CLR,,,,,,VCTS", True), ("5.00,,CLR,,,,,,-SN", True),
])
def test_weather_that_could_close_an_airport(row, bad, tmp_path):
    (tmp_path / "SJC-2026-12-10.csv").write_text(METARS.format(row))
    sky = weather.Weather(tmp_path)
    assert sky.bad("SJC", ts(DAY, "20:00")) is bad       # the storm three hours later does not count
    (tmp_path / "SFO-2026-12-10.csv").write_text(METARS.splitlines()[0])
    assert sky.bad("SFO", ts(DAY, "20:00")) is None


def test_a_low_return_is_not_reported():
    assert one(BACK, LATE)["at"] == "SEA"
    assert one(BACK | {"top": 3000}, LATE)["at"] is None


def test_a_day_with_a_hole_in_it_is_noticed():
    tomorrow = shift(DAY, 1)
    def flown(quiet=None):
        out = {DAY: [], tomorrow: []}
        for d, hours in ((DAY, range(12, 24)), (tomorrow, range(2))):
            for h in hours:
                out[d] += [{"off": ts(d, f"{h:02}:30")}] * (299 if (d, h) == quiet else 300)
        return out
    assert not s.blind(flown(), DAY)
    assert s.blind(flown((DAY, 21)), DAY) and s.blind(flown((tomorrow, 1)), DAY)


def test_the_airline_on_the_ticket():
    flown = pd.DataFrame({"operator": ["MQ", "OO", "OO", "OO", "OO"], "flight": [3400, 5000, 5000, 6100, 6100], "airline": ["AA", "UA", "UA", "AA", "DL"]})
    assert s.airlines(flown) == {("MQ", 3400): "AA", ("MQ", 0): "AA", ("OO", 5000): "UA"}


def test_days_are_added_to_what_is_published(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    day = lambda d, held: {"date": d, "compared": 5, "days": 14, "flights": [], "held": held}  # noqa: E731
    s.publish([day("2026-12-02", {"AA1-BOS-JFK": "why"})], a, b)
    s.publish([day("2026-12-01", {})], a, b)
    assert list(json.loads(a.read_text())["days"]) == ["2026-12-01", "2026-12-02"]
    assert "why" not in a.read_text() and json.loads(b.read_text()) == {"2026-12-02": {"AA1-BOS-JFK": "why"}}


class Cached:
    def __init__(self, *days): self.held = days
    def days(self): return sorted(self.held)


def test_only_days_that_would_change_are_built():
    span = lambda a, b: [shift(DAY, n) for n in range(a, b + 1)]  # noqa: E731
    tracks = Cached(*span(-8, 1))
    # The newest file only ends the day before it.
    assert s.due(tracks, {}, shift(DAY, -30)) == span(-8, 0)
    assert s.due(Cached(*span(-3, 1)), {}, shift(DAY, -30)) == []         # too little to compare with
    done = {d: {"days": 9} for d in span(-8, 0)}
    assert s.due(tracks, done, shift(DAY, -30)) == span(-7, -1)      # ten days around these now
    assert s.due(tracks, {d: {"days": 10} for d in done}, shift(DAY, -30)) == []
    assert s.due(tracks, {}, DAY) == []           # official


FLIGHT = {"al": "AA", "fl": 1, "o": "BOS", "d": "JFK"}


@pytest.mark.parametrize("reported, listed, left", [
    ({}, [], 2), ({"2026-12-02": {1}}, [], 1), ({"2026-12-03": {1}}, [], 1), ({"2026-12-01": {1}, "2026-12-04": {1}}, [], 2), ({}, ["AA1-BOS-JFK"], 1),
])
def test_a_published_flight_goes_once_an_incident_is_known(reported, listed, left, tmp_path, monkeypatch):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    flights = [FLIGHT, FLIGHT | {"fl": 11}]
    s.publish([{"date": "2026-12-02", "compared": 5, "days": 9, "flights": flights, "held": {}}], a, b)
    real = s.json.loads
    monkeypatch.setattr(s.json, "loads", lambda t: {"2026-12-02": listed} if '"2026-01-03"' in t else real(t))
    s.publish([], a, b, "2026-11-30", reported)
    assert len(real(a.read_text())["days"]["2026-12-02"]["flights"]) == left
    assert ("AA1-BOS-JFK" in b.read_text()) == (left == 1)


def test_official_days_leave_the_estimates(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    s.publish([{"date": d, "compared": 5, "days": 9, "flights": [FLIGHT], "held": {}} for d in ("2026-11-30", "2026-12-01")], a, b)
    s.publish([], a, b, "2026-11-30")
    assert list(json.loads(a.read_text())["days"]) == ["2026-12-01"]


def test_the_faas_incident_statements():
    got = faa.parse_statements("""<h3>December 21, 2026</h3><p><strong>Orlando&nbsp;</strong></p><p>American Airlines Flight 2821 landed safely</p>
        <h3>December 20, 2026</h3><p>A Cessna 172 landed on Highway 70.</p><h3>December 15, 2026</h3><p>Airlines Flight 8 struck the tail
        of Endeavor <b>Flight&nbsp;5264</b>.</p><h3>Other information</h3>""")
    assert got == {"2026-12-21": {2821}, "2026-12-20": set(), "2026-12-15": {8, 5264}}


def test_unreadable_statements_stop_the_update(monkeypatch):
    class Page:
        text = "<html>Access denied</html>"
        def raise_for_status(self): pass
    monkeypatch.setattr(faa.requests, "get", lambda *a, **k: Page)
    monkeypatch.setattr(Page, "raise_for_status", staticmethod(lambda: None))
    with pytest.raises(ProviderUnavailable):
        faa.statements()


@pytest.mark.parametrize("address, reg", [("a00001", "N1"), ("a00002", "N1A"), ("adf7c7", "N99999"), ("a00724", "N1000Z"), ("a00725", "N10000"),
                                          ("c00001", ""), ("", ""), ("~a0000", "")])
def test_registrations(address, reg):
    assert tail(address) == reg


@pytest.mark.parametrize("cs, want", [("AAL180Q", "AAL1180"), ("AAL21G", "AAL3021"), ("AAL894P", "AAL894"), ("AAL361R", "AAL2361"),
                                      ("AAL180Z", "AAL180Z"), ("DAL506A", "DAL506"), ("UAL1200T", "UAL1200"),
                                      ("SKW420W", "SKW420W"), ("AAL180", "AAL180")])
def test_lettered_callsigns_are_read_as_flight_numbers(cs, want):
    assert s.plain(cs) == want


def test_a_letter_marks_yesterdays_flight():
    tomorrow = shift(DAY, 1)
    american = {k: [v[0] | {"cs": "AAL1180"}] for k, v in week(skip=(1,)).items()}
    late = leg(tomorrow, cs="AAL180Q", off="13:00", on="15:00")
    assert one(late, others=american)["late"] == 19 * 60       # tomorrow's own need not have flown
    assert one(late | {"cs": "AAL1180"}, others=american) is None     # without the letter, it may be a weekend timetable
    assert one(late | {"off": ts(tomorrow, "18:20")}, others=american) is None


def test_a_flight_that_came_back_and_left_the_next_day_is_one_story():
    r = one(BACK, leg(shift(DAY, 1), off="13:00", on="15:00"), others=week(skip=(1,)))
    assert (r["at"], r["late"], r["first"]["d"]) == ("SEA", 19 * 60, "SEA")


def test_an_archive_that_does_not_answer_is_not_taken_for_no_weather(tmp_path, monkeypatch):
    class Busy:
        ok, text = False, "Too many requests"
    asked = []
    monkeypatch.setattr(weather, "PAUSE", 0)
    monkeypatch.setattr(weather.requests, "get", lambda *a, **k: asked.append(1) or Busy)
    with pytest.raises(LookupError):
        weather.Weather(tmp_path).bad("SJC", ts(DAY, "12:00"))
    assert len(asked) == 5

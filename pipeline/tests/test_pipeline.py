import json

import numpy as np
import pandas as pd
import pytest

from pipeline import accidents, cli, ntsb
from pipeline.awards.engine import give
from pipeline.providers import aeroapi, bts, faa
from pipeline.providers.base import ProviderUnavailable
from pipeline.reporting import build
from pipeline.reporting.ledger import Ledger
from pipeline.schema import conform
from pipeline.scoring.engine import COMPONENTS, contributions, rank, rankable, score
from pipeline.storytelling.engine import T, Picker, deck, perspective, render, timeline

BASE = {"months": [], "flights": 0, "typical_taxi": {}, "p": [], "misery": []}


def flight(**k):
    """An operated flight; override anything. Clocks are kept consistent."""
    f = dict(date="2026-10-05", airline="AA", operator="AA", flight=1, origin="AAA", dest="BBB",
             sched_dep=600, sched_elapsed=90, dep_delay=0, taxi_out=15, taxi_in=5, air=60, distance=300, tz=0)
    f.update(k)
    f["sched_arr"] = f["sched_dep"] + f["sched_elapsed"] + f["tz"]
    if not f.get("cancelled"):
        if "arr_delay" not in f:
            f["arr_delay"] = f["dep_delay"] + f["taxi_out"] + f["air"] + f["taxi_in"] - f["sched_elapsed"]
        f["dep"] = f["sched_dep"] + f["dep_delay"]
        f["wheels_off"] = f["dep"] + f["taxi_out"]
        if f["arr_delay"] is not None:
            f["arr"] = f["sched_arr"] + f["arr_delay"]
            f["wheels_on"] = f["arr"] - f["taxi_in"]
    else:
        for c in ("dep_delay", "taxi_out", "taxi_in", "air"):
            if c not in k: f[c] = None
    return f


def table(*fs):
    return conform(pd.DataFrame(list(fs)))


def misery(**k):
    return score(table(flight(**k)))[0].iloc[0]


# --- the Misery Index -------------------------------------------------------

def test_on_time_is_no_misery():
    assert misery() == 0


def test_short_flight_with_gate_returns_beats_longer_transcon_delay():
    short = misery(sched_elapsed=60, dep_delay=300, air=40, gate_return_min=150, gate_return_longest=90, first_dep=610)
    transcon = misery(sched_elapsed=330, dep_delay=480, air=310, distance=2475)
    assert short > transcon


def test_same_delay_hurts_more_on_a_shorter_flight():
    assert misery(sched_elapsed=60, arr_delay=180) > misery(sched_elapsed=300, arr_delay=180)


def test_diminishing_returns():
    a, b, c = (misery(arr_delay=m, sched_dep=400) for m in (120, 240, 360))
    assert b - a > c - b > 0


def test_bounded_even_when_everything_goes_wrong():
    m = misery(arr_delay=5000, taxi_out=600, gate_return_min=900, gate_return_longest=400, first_dep=600,
               diverted=True, div_reached=True, div_airports="AAA", div_ground=600, estimate_revisions=40)
    assert 95 < m < 100


def test_departure_delay_and_causes_are_not_counted_again():
    plain = misery(arr_delay=200)
    assert misery(arr_delay=200, dep_delay=200) == plain
    assert misery(arr_delay=200, cause_weather=200) == plain


def test_plain_cancellation_is_not_100_and_waiting_makes_it_worse():
    plain = misery(cancelled=True)
    assert plain == pytest.approx(45)
    assert plain < misery(cancelled=True, first_dep=600) < misery(cancelled=True, first_dep=600, gate_return_min=180) < 100


def test_missing_is_neutral_and_reported_as_missing():
    _, sev = score(table(flight(arr_delay=100)))
    assert np.isnan(sev["revisions"].iloc[0]) and np.isnan(sev["diversion"].iloc[0])
    assert misery(arr_delay=100, estimate_revisions=0) == misery(arr_delay=100)


def test_normal_taxi_for_the_airport_is_free():
    df = table(flight(taxi_out=30, arr_delay=0))
    assert score(df, {"AAA": 30})[0].iloc[0] == 0 < score(df, {"AAA": 12})[0].iloc[0]


def test_overnight_counts_only_unplanned_night_hours():
    redeye = misery(sched_dep=1380, sched_elapsed=300, arr_delay=0)
    assert redeye == 0
    assert misery(sched_dep=1200, arr_delay=300) > misery(sched_dep=600, arr_delay=300)


def test_diverted_home_is_worse_than_diverted_elsewhere():
    k = dict(arr_delay=300, diverted=True, div_reached=True)
    assert misery(**k, div_airports="AAA") > misery(**k, div_airports="CCC")


def test_ranking_uses_unrounded_scores():
    r = rank(pd.Series([90.00001, 90.00002, 90.0]), pd.Series([True] * 3))
    assert list(r) == [2, 1, 3]


def test_contributions_add_up_to_the_index():
    m, sev = score(table(flight(arr_delay=300, taxi_out=90, gate_return_min=60, gate_return_longest=60, first_dep=600)))
    assert sum(p for _, p in contributions({k: sev[k].iloc[0] for k in COMPONENTS})) == pytest.approx(m.iloc[0])


# --- safety -----------------------------------------------------------------

def test_diversion_with_no_recorded_landing_is_never_ranked():
    df = table(flight(arr_delay=None, diverted=True, div_reached=False, div_airports=""), flight(flight=2, arr_delay=60))
    assert list(rankable(df)) == [False, True]
    p = build.prepare(df, BASE, {})
    assert np.isnan(p["rank"].iloc[0]) and p["rank"].iloc[1] == 1


def month(*fs, days=30):
    """`fs`, plus an unrelated aircraft flying daily so the table spans the month."""
    return table(*fs, *[flight(date=f"2026-10-{d:02d}", flight=900, tail="OTHER") for d in range(1, days + 1)])


def held(*fs, after=None, days=30):
    return [bool(w) for w in accidents.hold(month(*fs, days=days), after)[:len(fs)]]


DIVERTED = dict(diverted=True, div_airports="PHL", arr_delay=None)


def test_landed_accidents_are_held_when_the_aircraft_goes_quiet():
    # The shapes of WN1380 (2018), AA1006 (2025) and UA2477 (2024) in BTS.
    assert held(flight(tail="N1", **DIVERTED)) == [True]
    assert held(flight(tail="N1", diverted=True, div_reached=True, div_airports="DEN", arr_delay=600)) == [True]
    assert held(flight(tail="N1", arr_delay=-23)) == [True]


def test_an_aircraft_back_at_work_is_fair_game():
    back = lambda d: flight(date=f"2026-10-{d:02d}", flight=2, tail="N1")  # noqa: E731
    later = flight(date="2026-10-29", flight=3, tail="N1")
    assert held(flight(tail="N1", **DIVERTED), back(6))[0] is False
    assert held(flight(tail="N1", **DIVERTED), back(9))[0] is True      # 4 days: too long after trouble
    assert held(flight(tail="N1"), back(9))[0] is False                 # but not after a normal flight
    assert held(flight(tail="N1"), back(12), later)[0] is True


def test_a_cancelled_flight_does_not_prove_the_aircraft_is_back():
    assert held(flight(tail="N1", **DIVERTED), flight(date="2026-10-06", flight=2, tail="N1", cancelled=True))[0] is True


def test_plain_cancellations_are_not_held():
    assert held(flight(tail="N1", cancelled=True)) == [False]


def test_other_legs_and_knock_on_cancellations_are_held_too():
    assert held(flight(tail="N1", **DIVERTED), flight(origin="BBB", dest="CCC", tail="N2", cancelled=True),
                flight(flight=7, sched_dep=900, tail="N1", cancelled=True), flight(flight=8, tail="N3", cancelled=True)) == [True, True, True, False]


def test_month_end_waits_for_the_next_month():
    last, calm = flight(date="2026-10-30", tail="N1", **DIVERTED), flight(date="2026-10-30", flight=2, tail="N2")
    assert held(last, calm) == [True, False]
    november = table(flight(date="2026-11-01", tail="N1"), flight(date="2026-11-20", tail="N2"))
    assert held(last, calm, after=november) == [False, True]


def test_trouble_without_a_tail_number_is_held():
    assert held(flight(**DIVERTED), flight(flight=2)) == [True, False]


def test_held_flights_get_no_jokes_and_go_to_review(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "DATA", tmp_path); monkeypatch.setattr(build, "REVIEW", tmp_path / "review/held.json")
    base = {**BASE, "p": [0, 100], "misery": [0, 100]}
    cov = aeroapi.Coverage("t", "", "historical", "t")
    day = table(flight(flight=1, arr_delay=900, held="quiet"), flight(flight=2, arr_delay=100), flight(flight=3, held="quiet"))
    day = pd.concat([day] + [table(flight(flight=n, arr_delay=50)) for n in range(10, 20)], ignore_index=True)
    r = build.build_day(day, cov, base, {}, True)
    assert r["winner"] == "AA2-AAA-BBB" and "AA1-AAA-BBB" not in r["flights"]
    assert r["held"] == {"AA1-AAA-BBB": "quiet"}            # AA3 would never have been published
    rec = json.loads((tmp_path / "lookup/2026-10-05/AA-1.json").read_text())["AA1-AAA-BBB"]
    got = dict(zip(build.FIELDS, rec))
    assert got["rank"] is None and got["deck"] is None and got["tl"] == got["px"] == []
    build.publish([r])
    assert "held" not in json.loads(build.report_path("2026-10-05").read_text())
    assert json.loads(build.REVIEW.read_text()) == {"2026-10-05": {"AA1-AAA-BBB": "quiet"}}

    # A person can release it, and the review list empties.
    build.dump(tmp_path / "reference/cleared.json", {"2026-10-05": ["AA1-AAA-BBB"]})
    r = build.build_day(day, cov, base, {}, False)
    assert r["winner"] == "AA1-AAA-BBB" and r["held"] == {}
    build.publish([r])
    assert json.loads(build.REVIEW.read_text()) == {}

    # The exclusions list always wins.
    build.dump(tmp_path / "reference/exclusions.json", {"2026-10-05": ["AA1-AAA-BBB"]})
    assert build.build_day(day, cov, base, {}, False)["winner"] == "AA2-AAA-BBB"


# --- BTS normalisation --------------------------------------------------------

def raw(**k):
    r = {c.strip(): None for c in bts.USE}
    r.update(FlightDate="2026-10-05", Marketing_Airline_Network="AS", Flight_Number_Marketing_Airline="11",
             Operating_Airline="AS", Origin="SEA", Dest="JFK", CRSDepTime="2200", CRSArrTime="0630",
             CRSElapsedTime="330", DepDelay="0", ArrDelay="0", TaxiOut="15", TaxiIn="5", AirTime="310",
             Cancelled="0", Diverted="0", Distance="2422")
    r.update(k)
    return bts.normalise(pd.DataFrame([r])).iloc[0]


def test_red_eye_with_timezones_arrives_the_next_day():
    r = raw()
    assert r.sched_arr == 1440 + 390 and r.arr == r.sched_arr


def test_date_line():
    r = raw(Origin="GUM", Dest="HNL", CRSDepTime="0700", CRSArrTime="1820", CRSElapsedTime="440")
    assert r.sched_arr == 18 * 60 + 20 - 1440


def test_diverted_flight_uses_its_diversion_arrival():
    r = raw(Diverted="1", DivReachedDest="1", ArrDelay=None, DivArrDelay="400", Div1Airport="SEA")
    assert r.arr_delay == 400 and r.div_airports == "SEA"


def test_first_departure_lands_on_the_right_day():
    r = raw(CRSDepTime="2300", CRSArrTime="0730", DepDelay="120", FirstDepTime="2310", TotalAddGTime="50", LongestAddGTime="50")
    assert r.first_dep == 23 * 60 + 10 and r.dep == 1500


def test_impossible_gate_return_time_is_not_believed():
    r = raw(DepDelay="100", FirstDepTime="2200", TotalAddGTime="588", LongestAddGTime="60")
    assert r.gate_return_min == 60
    r = raw(DepDelay="100", FirstDepTime="2200", TotalAddGTime="588", LongestAddGTime="588")
    assert np.isnan(r.gate_return_min)


def test_codeshare_duplicates_are_dropped():
    r = {c.strip(): None for c in bts.USE}
    assert bts.normalise(pd.DataFrame([{**r, "Duplicate": "Y", "Diverted": "0", "FlightDate": "2026-10-05"}])).empty


# --- storytelling ---------------------------------------------------------------

def told(**k):
    df = build.prepare(table(flight(**k)), BASE, {})
    return build.facts(df.to_dict("records")[0])


def test_story_is_deterministic_and_rotates_daily():
    f = told(arr_delay=400, dep_delay=400)
    assert timeline(f, Picker("2026-10-05")) == timeline(f, Picker("2026-10-05"))
    pools = [deck(f, Picker(f"2026-10-{d:02d}"))[1] for d in range(1, 29)]
    assert all(a != b for a, b in zip(pools, pools[1:]))


def test_boarding_is_never_invented():
    kinds = {r[0] for r in timeline(told(arr_delay=300, gate_return_min=60, gate_return_longest=60, first_dep=605), Picker("2026-10-05"))}
    assert "boarded" not in kinds and {"first_dep", "back_gate"} <= kinds


def test_return_time_omitted_when_there_were_several_stints():
    rows = timeline(told(dep_delay=300, gate_return_min=90, gate_return_longest=60, first_dep=605), Picker("2026-10-05"))
    assert [r[1] for r in rows if r[0] == "back_gate"] == [None]


def test_cancelled_time_is_not_invented():
    rows = timeline(told(cancelled=True), Picker("2026-10-05"))
    assert rows[-1][0] == "cancelled" and rows[-1][1] is None


def test_perspective_numbers_are_right():
    f = told(dep_delay=300, air=60, gate_return_min=105, gate_return_longest=105, first_dep=600)
    f["beaten"] = 3
    got = {r[0]: r[2:] for r in perspective(f, Picker("2026-10-05"), 99)}
    assert got["ground_ratio"] == ["2.0"]           # (105 + 15) / 60
    assert got["beaten"] == ["3", "flights"]
    assert got["films"] == ["2"]                    # 290 minutes late
    assert got["mph"][0] == "47"                    # 300 miles in 380 minutes


def test_later_but_sooner():
    df = table(flight(flight=1, sched_dep=600, dep_delay=300), flight(flight=2, sched_dep=700),
               flight(flight=3, sched_dep=650), flight(flight=4, sched_dep=500), flight(flight=5, sched_dep=700, dest="CCC"))
    assert list(build.later_but_sooner(df)) == [2, 0, 0, 0, 0]


def test_every_template_renders_without_leftovers():
    ctx = dict(origin="A", dest="B", div="C", arrday="Tuesday", depday="Monday")
    p4 = ["1", "2", "3", "4"]
    for pool, vs in T["timeline"].items():
        for i in range(len(vs)): assert "{" not in render("timeline", ["x", 0, pool, i, *p4], ctx)
    for pool, vs in T["deck"].items():
        for i in range(len(vs)): assert "{" not in render("deck", [pool, i], ctx)
    for key, v in T["perspective"].items():
        assert v["art"]
        for i in range(len(v["text"])): assert "{" not in render("perspective", [key, i, *p4], ctx)


def test_no_jokes_about_the_wrong_things():
    text = json.dumps(T).lower()
    for w in ("crash", "medical", "injur", "died", "death", "emergency", "smoke", "engine", "terror"):
        assert w not in text


# --- awards, ledger, providers -----------------------------------------------------

def test_awards_need_evidence():
    day = build.prepare(table(flight(), flight(flight=2)), BASE, {})
    assert give(day) == []


def test_awards():
    day = build.prepare(table(
        flight(flight=1, taxi_out=120), flight(flight=2, arr_delay=300, diverted=True, div_reached=True, div_airports="AAA"),
        flight(flight=3, cancelled=True, first_dep=600, gate_return_min=100, gate_return_longest=100),
        flight(flight=4, arr_delay=-35), flight(flight=5, sched_dep=1200, dep_delay=300)), BASE, {"AAA-BBB": 100})
    got = {a["key"]: a["id"].split("-")[0] for a in give(day)}
    assert got == {"scenic_route": "AA1", "boomerang": "AA2", "betrayal": "AA3", "nowhere_fast": "AA3",
                   "lucky": "AA4", "hotel": "AA5", "driven": "AA5"}


def test_issue_numbers_are_permanent(tmp_path):
    p = tmp_path / "issues.json"
    a = Ledger(p); assert a.issue("2026-10-01", "X") == 2; assert a.issue("2026-10-02", "Y") == 3; a.save()
    b = Ledger(p)
    assert b.issue("2026-01-01", "OLD") == 4            # a backfill joins the end
    assert b.issue("2026-10-01", "Z") == 2              # corrected data keeps the number
    assert b.issued["2026-10-01"]["revised"] == ["X"]
    assert b.issue("2026-12-21", "WORSE") == 5          # somebody had it worse, and No. 1 stays with the story
    assert "1" in b.reserved


def test_faa_ignores_partial_closures():
    xml = """<A><Update_Time>now</Update_Time>
    <Ground_Delay><ARPT>MSP</ARPT><Reason>snow</Reason><Avg>2 hours</Avg></Ground_Delay>
    <Airport><ARPT>LAX</ARPT><Reason>!LAX AD AP CLSD TO NON SKED TRANSIENT GA</Reason><Reopen>x</Reopen></Airport>
    <Airport><ARPT>SNA</ARPT><Reason>!SNA AD AP CLSD DLY 0700-1415</Reason><Reopen>x</Reopen></Airport>
    <Airport><ARPT>ASE</ARPT><Reason>!ASE 1/1 ASE AD AP CLSD 2612</Reason><Reopen>x</Reopen></Airport></A>"""
    assert [r["airport"] for r in faa.parse(xml)["rows"]] == ["MSP", "ASE"]


def test_aeroapi_is_off_without_key_and_licence(monkeypatch):
    monkeypatch.delenv("AEROAPI_KEY", raising=False)
    with pytest.raises(ProviderUnavailable): aeroapi.AeroAPIProvider()
    monkeypatch.setenv("AEROAPI_KEY", "test"); monkeypatch.delenv("AEROAPI_LICENSE_CONFIRMED", raising=False)
    with pytest.raises(ProviderUnavailable): aeroapi.AeroAPIProvider()


def test_aeroapi_normalises_local_clocks():
    f = dict(operator_iata="AS", flight_number="11", route_distance=697,
             origin=dict(code_iata="SEA", timezone="America/Los_Angeles", city="Seattle"),
             destination=dict(code_iata="SJC", timezone="America/Los_Angeles", city="San Jose"),
             scheduled_out="2026-12-22T02:33:00Z", actual_out="2026-12-22T07:38:00Z", actual_off="2026-12-22T08:00:00Z",
             actual_on="2026-12-22T09:48:00Z", actual_in="2026-12-22T10:00:00Z", scheduled_in="2026-12-22T04:43:00Z")
    r = aeroapi.normalise([f], "2026-12-21").iloc[0]
    assert (r.sched_dep, r.wheels_off, r.arr, r.arr_delay) == (1113, 1440, 1560, 317)


def test_a_month_shared_by_workers_is_downloaded_once_first(monkeypatch):
    log = []

    class Pool:
        def __init__(self, max_workers): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def map(self, fn, jobs): log.append("workers"); return []

    monkeypatch.setattr(cli, "ProcessPoolExecutor", Pool)
    monkeypatch.setattr(bts.BTSProvider, "month", lambda self, y, m: log.append((y, m)))
    cli._run([("2026-10", {"a"}, False), ("2026-10", {"b"}, False), ("2026-09", {"c"}, False)], 4)
    assert log == [(2026, 10), (2026, 11), "workers"]     # November shows what October's aircraft did next


def test_auto_rechecks_the_end_of_the_last_month(monkeypatch):
    jobs = []
    monkeypatch.setattr(cli.build, "_load", lambda p, d: {"latest": "2026-10-31"} if p.stem == "meta" else d)
    monkeypatch.setattr(ntsb, "latest", lambda ym: ntsb.load())
    monkeypatch.setattr(ntsb, "save", lambda d: None)
    monkeypatch.setattr(bts.BTSProvider, "published", staticmethod(lambda y, m: (y, m) == (2026, 11)))
    monkeypatch.setattr(cli, "_run", lambda j, w: jobs.extend(j) or [])
    monkeypatch.setattr(cli.build, "publish", lambda rs: None)
    monkeypatch.setattr(cli, "Date", type("D", (), {"today": staticmethod(lambda: __import__("datetime").date(2027, 1, 5))}))
    cli.main(["auto"])
    assert jobs == [("2026-10", set(), {f"2026-10-{d}" for d in range(25, 32)}), ("2026-11", set(), True)]


def test_excluded_flights_are_not_published():
    listed = json.loads((build.DATA / "reference/exclusions.json").read_text())
    assert listed and list(listed) == sorted(listed)
    alltime = {(r[1], r[0]) for r in json.loads((build.DATA / "indexes/alltime.json").read_text())}
    issued = json.loads((build.DATA / "indexes/issues.json").read_text())["issued"]
    for date, ids in listed.items():
        path = build.DATA / f"reports/{date.replace('-', '/')}.json"
        if not path.exists(): continue
        r = json.loads(path.read_text())
        month = json.loads((build.DATA / f"indexes/halls/{date[:7]}.json").read_text())
        shown = {r["winner"], issued[date]["id"], *r["flights"], *(h[0] for h in r["hall"]), *(a[1] for a in r["awards"]),
                 *(h[0] for h in month[date])}
        assert not shown & set(ids), date
        assert not alltime & {(date, i) for i in ids}, date


def _legs():
    leg = lambda date, n, o, d, tail: dict(date=date, airline="UA", flight=n, origin=o, dest=d, tail=tail)  # noqa: E731
    return pd.DataFrame([leg("2026-03-01", 1, "AAA", "BBB", "N1"), leg("2026-03-02", 2, "BBB", "CCC", "N1"),
                         leg("2026-03-03", 3, "CCC", "DDD", "N1"), leg("2026-03-05", 4, "DDD", "EEE", "N1"),
                         leg("2026-03-02", 5, "AAA", "CCC", "N2")])


def test_every_flight_near_an_ntsb_case_is_held_until_one_is_named():
    cases = [["2026-03-02", "N1", "DCA26LA001"]]
    why = ntsb.hold(_legs(), cases, {})
    assert list(why != "") == [True, True, True, False, False] and "DCA26LA001" in why[1]
    assert not (ntsb.hold(_legs(), cases, {"2026-03-02": ["UA2-BBB-CCC"]}) != "").any()     # exclusions.json holds that one
    assert (ntsb.hold(_legs(), cases, {"2026-03-02": ["UA5-AAA-CCC"]}) != "").sum() == 3    # that was another aircraft


def _tables(**renamed):
    e = pd.DataFrame({"ev_id": ["1", "2", "3"], "ntsb_no": ["A", "B", "C"],
                      "ev_date": ["03/02/26 00:00:00", "03/09/26 00:00:00", "11/30/26 00:00:00"]})
    a = pd.DataFrame({"ev_id": ["1", "2", "3"], "regis_no": ["n1 ", "N2", "N3"], "far_part": ["121", "091", None]})
    return e.rename(columns=renamed), a


def test_ntsb_tables_are_reduced_to_airline_cases():
    assert ntsb.parse(*_tables()) == {"through": "2026-11-30", "records": [["2026-03-02", "N1", "A"], ["2026-11-30", "N3", "C"]]}
    with pytest.raises(ProviderUnavailable):
        ntsb.parse(*_tables(ev_date="renamed"))


def test_a_month_waits_until_ntsb_covers_it(monkeypatch):
    def down(): raise ProviderUnavailable("down")
    monkeypatch.setattr(ntsb, "load", lambda: {"through": "2026-11-30", "records": []})
    monkeypatch.setattr(ntsb, "fetch", down)
    assert ntsb.latest("2026-10")["through"] == "2026-11-30"        # the saved copy is new enough
    with pytest.raises(ProviderUnavailable): ntsb.latest("2026-11")
    monkeypatch.setattr(ntsb, "fetch", lambda: {"through": "2026-12-13", "records": []})
    with pytest.raises(ProviderUnavailable): ntsb.latest("2026-11")
    monkeypatch.setattr(ntsb, "fetch", lambda: {"through": "2026-12-14", "records": []})
    assert ntsb.latest("2026-11")


def test_a_damaged_download_is_retried_then_refused(monkeypatch, tmp_path):
    tries = []

    class Cut:
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def raise_for_status(self): pass
        def iter_content(self, n): tries.append(1); return [b"PK half a file"]

    monkeypatch.setattr(ntsb.requests, "get", lambda *a, **k: Cut())
    monkeypatch.setattr(ntsb.time, "sleep", lambda s: None)
    with pytest.raises(ProviderUnavailable): ntsb._download(tmp_path / "x.zip")
    assert len(tries) == ntsb.TRIES


def _auto(monkeypatch, latest):
    log = {"jobs": [], "published": 0, "saved": []}
    files = {"meta": {"latest": "2026-10-31"}, "dates": [["2026-03-01"], ["2026-03-02"], ["2026-10-31"]]}
    monkeypatch.setattr(cli.build, "_load", lambda p, d: files.get(p.stem, d))
    monkeypatch.setattr(bts.BTSProvider, "published", staticmethod(lambda y, m: (y, m) == (2026, 11)))
    monkeypatch.setattr(cli, "Date", type("D", (), {"today": staticmethod(lambda: __import__("datetime").date(2027, 1, 5))}))
    monkeypatch.setattr(ntsb, "load", lambda: {"through": "2026-11-30", "records": [["2026-10-31", "N9", "OLD"]]})
    monkeypatch.setattr(ntsb, "save", lambda d: log["saved"].append(d["through"]))
    monkeypatch.setattr(ntsb, "latest", latest)
    monkeypatch.setattr(cli, "_run", lambda j, w: log["jobs"].extend(j) or [])
    monkeypatch.setattr(cli.build, "publish", lambda rs: log.update(published=1))
    return log


def test_nothing_is_published_when_ntsb_cannot_be_checked(monkeypatch):
    def down(ym): raise ProviderUnavailable("down")
    log = _auto(monkeypatch, down)
    with pytest.raises(SystemExit, match="2026-11 not published"): cli.main(["auto"])
    assert log == {"jobs": [], "published": 0, "saved": []}


def test_newly_filed_cases_recheck_published_days(monkeypatch):
    new = {"through": "2026-12-31", "records": [["2026-03-02", "N1", "NEW"], ["2026-10-31", "N9", "OLD"]]}
    log = _auto(monkeypatch, lambda ym: new)
    cli.main(["auto"])
    assert log["jobs"][0] == ("2026-03", set(), {"2026-03-01", "2026-03-02"}) and log["jobs"][-1] == ("2026-11", set(), True)
    assert log["published"] and log["saved"] == ["2026-12-31"]


def test_a_failed_build_keeps_the_old_ntsb_copy(monkeypatch):
    log = _auto(monkeypatch, lambda ym: {"through": "2026-12-31", "records": []})
    def broken(*a): raise RuntimeError("broken")
    monkeypatch.setattr(cli, "_run", broken)
    with pytest.raises(RuntimeError): cli.main(["auto"])
    assert log["saved"] == ["2026-12-31", "2026-11-30"] and not log["published"]

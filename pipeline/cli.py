"""python -m pipeline <command>

  demo                          build the labelled demonstration report
  month 2026-10 [2026-09 ...]   build daily reports from BTS (add --lookup)
  auto                          build any BTS month published since the last report
  lookup --days 31              rebuild the flight lookup for the newest days
  live                          snapshot FAA airport conditions
  diversions [2026-12-22]       diverted flights from aircraft tracks, newest day by default
  suspects [2026-12-16 ...]     likeliest unluckiest flights, from tracks already downloaded; by default,
                                every day that is new or has more days around it than last time
  tracks 2026-12-16 ...         download days of aircraft tracks, 3.5 GB each
  current 2026-12-22            partial report through AeroAPI, if configured
  baselines 2026-01 ...         refreeze historical baselines
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import date as Date, datetime, timezone
from pathlib import Path

from . import accidents, ntsb
from .providers.base import ProviderUnavailable
from .providers.bts import BTSProvider
from .reporting import baselines, build


def _drives():
    p = Path("data/reference/drive_times.json")
    return json.loads(p.read_text()) if p.exists() else {}


def _month_after(ym):
    try:
        return BTSProvider().month(*map(int, _next(ym).split("-")))[accidents.NEEDS]
    except ProviderUnavailable:
        return None


def _month_job(job):
    """`reports` is True for the whole month, or the set of dates wanted."""
    ym, lookup_dates, reports = job
    y, m = map(int, ym.split("-"))
    p = BTSProvider()
    df, base, drives = p.month(y, m), baselines.load(), _drives()
    # Judged on whole months, because the evidence is what each aircraft did next.
    held = accidents.hold(df, _month_after(ym))
    known = ntsb.hold(df, ntsb.load()["records"], build._load(build.DATA / "reference/exclusions.json", {}))
    df = df.assign(held=held.where(known == "", known))
    out = []
    for d, day in df.groupby("date"):
        if reports is True or d in (reports or ()) or d in lookup_dates:
            out.append(build.build_day(day, p.coverage(), base, drives, d in lookup_dates))
    return out


def _suspects_job(job):
    from . import suspects
    date, reported = job
    from .providers.adsblol import Tracks
    meta = build._load(build.DATA / "indexes/meta.json", {})
    try:
        flown = BTSProvider().month(*map(int, meta["latest"][:7].split("-")))
        return suspects.build(Tracks(), date, suspects.airlines(flown), ntsb.load()["records"], baselines.load()["typical_taxi"],
                              set(flown["origin"]) | set(flown["dest"]), reported)
    except LookupError as e:
        print(f"skipped {date}: {e}")


def _run(jobs, workers):
    # Several jobs can share a month, so download and parse those once, up front.
    # Each job also reads the month after its own (see _month_after).
    months = [m for j in jobs for m in (j[0], _next(j[0]))]
    for ym in sorted({m for m in months if months.count(m) > 1}):
        try:
            BTSProvider().month(*map(int, ym.split("-")))
        except ProviderUnavailable:
            if ym in {j[0] for j in jobs}: raise
    with ProcessPoolExecutor(max_workers=min(workers, len(jobs)) or 1) as ex:
        return [r for rs in ex.map(_month_job, jobs) for r in rs]


def _publish(jobs, workers):
    """Build and publish, but only once NTSB has been checked. Raises if it cannot be."""
    before = ntsb.load()
    now = ntsb.latest(max(j[0] for j in jobs))
    # Cases filed since the last check can concern days that are already published.
    old = {tuple(r) for r in before["records"]}
    published = {r[0] for r in build._load(build.DATA / "indexes/dates.json", [])}
    again = {d for r in now["records"] if tuple(r) not in old for d in ntsb.near(r[0])} & published
    todo = {ym: (look, days) for ym, look, days in jobs}
    for d in sorted(again):
        look, days = todo.get(d[:7], (set(), set()))
        todo[d[:7]] = (look, days if days is True else days | {d})
    ntsb.save(now)
    try:
        reports = _run([(ym, *todo[ym]) for ym in sorted(todo)], workers)
        build.publish(reports)
    except BaseException:
        ntsb.save(before)       # so the next run still sees these cases as new
        raise
    return reports


def _days(yms):
    import calendar
    return [f"{ym}-{d:02d}" for ym in yms for d in range(1, calendar.monthrange(*map(int, ym.split('-')))[1] + 1)]


def _next(ym):
    y, m = map(int, ym.split("-"))
    return f"{y + m // 12}-{m % 12 + 1:02d}"


def main(argv=None):
    a = argparse.ArgumentParser(prog="pipeline", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("command", choices=["demo", "month", "auto", "lookup", "live", "diversions", "suspects", "tracks", "current", "baselines"])
    a.add_argument("when", nargs="*")
    a.add_argument("--lookup", action="store_true")
    a.add_argument("--days", type=int, default=31)
    a.add_argument("--workers", type=int, default=4)
    a.add_argument("--history", type=int, default=0, help="extra earlier days of tracks to download, 3.5 GB each")
    x = a.parse_args(argv)

    if x.command == "demo":
        from .providers.fixture import FixtureProvider
        p = FixtureProvider()
        r = build.build_day(p.flights(p.doc["date"]), p.coverage(), baselines.load(), _drives(), False)
        r["issue"], r["reported"] = 1, p.doc["reported"]
        r.pop("held")
        build.dump(build.DATA / "reports/demo.json", r)
        print("demo:", r["winner"], r["hall"][0][6])
    elif x.command == "month":
        rs = _publish([(ym, set(_days([ym])) if x.lookup else set(), True) for ym in x.when], x.workers)
        print(f"{len(rs)} reports")
    elif x.command == "auto":
        meta = build._load(build.DATA / "indexes/meta.json", {})
        last = meta["latest"][:7]
        ym, new = _next(last), []
        while ym <= Date.today().isoformat()[:7] and BTSProvider.published(*map(int, ym.split("-"))):
            new.append(ym); ym = _next(ym)
        if new:
            # The new month shows what became of aircraft at the end of the last one.
            recheck = set(_days([last])[-accidents.QUIET:])
            try:
                _publish([(last, set(), recheck)] + [(m, set(), True) for m in new], x.workers)
            except ProviderUnavailable as e:
                raise SystemExit(f"::error::{', '.join(new)} not published: {e}")
        print("new months:", ", ".join(new) or f"none; {ym} is not published yet")
    elif x.command == "lookup":
        want = [r[0] for r in build._load(build.DATA / "indexes/dates.json", [])][-x.days:]
        have = {p.name for p in (build.DATA / "lookup").glob("*")}
        need = [d for d in want if d not in have]
        if need:
            # Days are independent, so spread them over the workers.
            jobs = [(ym, set(ds[i::x.workers]), False) for ym in sorted({d[:7] for d in need})
                    for ds in [[d for d in need if d[:7] == ym]] for i in range(x.workers) if ds[i::x.workers]]
            _run(jobs, x.workers)
        gone = build.prune_lookup(x.days)
        print(f"lookup: {len(need)} built, {len(gone)} pruned")
    elif x.command == "live":
        from .providers import faa
        snap = faa.fetch()
        build.dump(build.DATA / "live/conditions.json", snap)
        print(f"live: {len(snap['rows'])} conditions")
    elif x.command == "diversions":
        from . import diversions
        from .providers.adsblol import Tracks
        path, tracks = build.DATA / "live/diversions.json", Tracks(workers=x.workers)
        # A US day ends in the next UTC day's file, so the newest complete one is two days back at most hours.
        now = datetime.now(timezone.utc).date().isoformat()
        for d in x.when or [diversions.shift(now, -n) for n in (2, 3)]:
            try:
                r = diversions.build(tracks, d, x.history)
            except ProviderUnavailable as e:
                print(f"skipped: {e}"); continue
            build.dump(path, r)
            print(f"diversions: {len(r['flights'])} on {d}, from {r['checked']} flights with a known route"); break
    elif x.command == "tracks":
        from .providers.adsblol import Tracks
        for d in x.when:
            print(f"tracks: {len(Tracks(workers=x.workers).day(d))} flights in the file for {d}")
    elif x.command == "suspects":
        from . import suspects
        from .providers import faa
        from .providers.adsblol import Tracks
        path, latest = build.DATA / "indexes/suspects.json", build._load(build.DATA / "indexes/meta.json", {})["latest"]
        when = x.when or suspects.due(Tracks(), build._load(path, {}).get("days", {}), latest)
        try:
            reported = faa.statements()
            if when: BTSProvider().month(*map(int, latest[:7].split("-")))     # once, before the workers all want it
        except ProviderUnavailable as e:
            # Nobody reads these lists before they go out, so without the check nothing does.
            raise SystemExit(f"::error::suspects not updated: {e}")
        with ProcessPoolExecutor(max_workers=max(1, min(x.workers, len(when)))) as ex:
            built = [b for b in ex.map(_suspects_job, [(d, reported) for d in when]) if b]
        suspects.publish(built, path, build.DATA / "review/suspects.json", latest, reported)
        build.refresh_meta()
        print(f"suspects: {len(built)} days ({', '.join(b['date'] for b in built)}), {sum(len(b['held']) for b in built)} flights held back")
    elif x.command == "current":
        from .providers.aeroapi import AeroAPIProvider
        if (build._load(build.DATA / "live/current.json", None) or {}).get("date") == x.when[0]:
            build.refresh_meta()
            print("current: already fetched"); return
        try:
            p = AeroAPIProvider()
            day = p.flights(x.when[0])
        except ProviderUnavailable as e:
            print(f"skipped: {e}"); return
        r = build.build_day(day, p.coverage(), baselines.load(), _drives(), False)
        r.pop("held")
        # Kept apart from the permanent collection: partial coverage earns no issue number.
        build.dump(build.DATA / "live/current.json", r)
        build.refresh_meta()
        print("current:", r["winner"])
    elif x.command == "baselines":
        ms = [BTSProvider().month(*map(int, m.split("-"))) for m in x.when]
        baselines.PATH.write_text(json.dumps(baselines.build(ms, x.when), separators=(",", ":")))

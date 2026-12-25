"""Hold flights whose aircraft appears in the NTSB accident database.

NTSB identifies the aircraft and the date, but usually not the flight, and its
times are UTC while its dates sometimes are not. So every flight the aircraft
made within a day of the event is held, until a person names the right one in
data/reference/exclusions.json. After that, only the named flight is held.

The database is free, needs no key, and is replaced on the first of each month.
"""
from __future__ import annotations

import io
import json
import shutil
import subprocess
import tempfile
import time
import zipfile
from datetime import date as Date, timedelta
from pathlib import Path

import pandas as pd
import requests

from .providers.base import ProviderUnavailable

URL = "https://data.ntsb.gov/avdata/FileDirectory/DownloadFile?fileID=avall.zip"
PATH = Path("data/reference/ntsb.json")     # {"through": newest event, "records": [[date, tail, case], ...]}
SINCE = "2018-01-01"                        # as far back as the BTS table goes
AIRLINE = {"121", "UNK", ""}                # leaves out private, charter and foreign operators
SETTLE = 14                                 # days past the end of a month, since cases are filed late
TRIES = 4


def load() -> dict:
    return json.loads(PATH.read_text()) if PATH.exists() else {"through": "", "records": []}


def save(data: dict) -> None:
    rows = ",\n".join(json.dumps(r) for r in data["records"])
    PATH.write_text(f'{{"through": "{data["through"]}", "records": [\n{rows}\n]}}\n')


def covers(data: dict, ym: str) -> bool:
    y, m = map(int, ym.split("-"))
    end = Date(y + m // 12, m % 12 + 1, 1) - timedelta(days=1)
    return data["through"] >= (end + timedelta(days=SETTLE)).isoformat()


def _download(path: Path) -> None:
    for n in range(TRIES):      # the server drops long transfers and cannot resume them
        if n: time.sleep(15 * n)
        try:
            with requests.get(URL, stream=True, timeout=60) as r:
                r.raise_for_status()
                with open(path, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            with zipfile.ZipFile(path) as z:
                if z.testzip() is None: return
            why = "damaged file"
        except (requests.RequestException, zipfile.BadZipFile) as e:
            why = type(e).__name__
        print(f"ntsb: download {n + 1} of {TRIES} failed ({why})")
    raise ProviderUnavailable("the NTSB database could not be downloaded")


def parse(events: pd.DataFrame, aircraft: pd.DataFrame) -> dict:
    try:
        when = pd.to_datetime(events["ev_date"], format="mixed", errors="coerce")
        events = events.assign(date=when.dt.strftime("%Y-%m-%d"))
        x = aircraft[["ev_id", "regis_no", "far_part"]].merge(events[["ev_id", "ntsb_no", "date"]], on="ev_id")
    except KeyError as e:
        raise ProviderUnavailable(f"the NTSB database has changed: no {e}") from e
    x["tail"] = x["regis_no"].fillna("").str.strip().str.upper()
    x = x[x["far_part"].fillna("").str.strip().isin(AIRLINE) & (x["tail"] != "") & (x["date"] >= SINCE)]
    if x.empty:
        raise ProviderUnavailable("the NTSB database has changed: no airline records")
    rows = sorted({(d, t, str(n)) for d, t, n in zip(x["date"], x["tail"], x["ntsb_no"])})
    return {"through": events["date"].max(), "records": [list(r) for r in rows]}


def fetch() -> dict:
    if not shutil.which("mdb-export"):
        raise ProviderUnavailable("mdbtools is not installed, so the NTSB database cannot be read")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "avall.zip"
        _download(path)
        with zipfile.ZipFile(path) as z:
            db = z.extract(next(n for n in z.namelist() if n.lower().endswith(".mdb")), tmp)
        try:
            tables = [subprocess.run(["mdb-export", db, t], capture_output=True, check=True).stdout
                      for t in ("events", "aircraft")]
        except subprocess.CalledProcessError as e:
            raise ProviderUnavailable("the NTSB database could not be read") from e
    return parse(*(pd.read_csv(io.BytesIO(t), dtype=str) for t in tables))


def latest(ym: str) -> dict:
    """The newest database, which must reach past the end of `ym`. Otherwise the month waits."""
    have = load()
    try:
        data = fetch()
        print(f"ntsb: {len(data['records'])} airline records, through {data['through']}")
    except ProviderUnavailable as e:
        if not covers(have, ym): raise
        print(f"::warning::{e}; using the copy that runs through {have['through']}")
        data = have
    if not covers(data, ym):
        raise ProviderUnavailable(f"the NTSB database stops at {data['through']}, too soon after {ym}")
    return data


def near(date: str) -> list[str]:
    return [(Date.fromisoformat(date) + timedelta(days=n)).isoformat() for n in (-1, 0, 1)]


def hold(df: pd.DataFrame, records: list, listed: dict) -> pd.Series:
    """Why each flight is held, or "". `listed` is exclusions.json: date -> flight ids."""
    why = pd.Series("", index=df.index)
    flown = set(df["tail"]) - {""}
    ids = (df["airline"] + df["flight"].astype(int).astype(str) + "-" + df["origin"] + "-" + df["dest"])
    for date, tail, case in records:
        if tail not in flown: continue
        legs = df.index[(df["tail"] == tail) & df["date"].isin(near(date))]
        if any(ids[i] in listed.get(df.at[i, "date"], ()) for i in legs):
            continue        # a person has already found the flight
        why[legs] = f"aircraft is in NTSB case {case}, dated {date}"
    return why

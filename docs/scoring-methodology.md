# The Misery Index

A number from 0 to 100 for how much a flight inconvenienced its passengers. It is deterministic, configurable in [`pipeline/scoring/config.json`](../pipeline/scoring/config.json), and says nothing about safety.

## Formula

```
misery = 100 × (1 − Π (1 − weightᵢ × severityᵢ))
```

Each severity is between 0 and 1. Every misfortune takes a share of what goodwill is left, so scores cannot exceed 100, extremes have diminishing returns, and a component nobody observed changes nothing.

`sat(x, s) = 1 − e^(−x/s)` is the diminishing-returns curve.

| Component | Weight | Severity |
|---|---|---|
| Late arrival | 0.80 | `0.65 × sat(late, 180) + 0.35 × sat(late ÷ scheduled duration, 2)`, where `late` is arrival delay less 10 minutes |
| Shut in on the ground | 0.45 | `sat(minutes, 120)`: taxi-out beyond the airport's median, plus gate-return stints, plus time on the ground at a diversion |
| Gate return | 0.25 | 0.6 for one stint, 1.0 when the record shows several |
| Diversion | 0.25 | 0.7 elsewhere, 1.0 back to the origin |
| Lost night | 0.25 | Unplanned minutes between 00:00 and 05:00 ÷ 240, for delays of an hour or more |
| Estimate revisions | 0.15 | `sat(count, 4)`, where observed |

**Cancelled** flights skip those and score `1 − 0.55 × (1 − 0.25 if it left the gate) × (1 − 0.45 × sat(wait, 120))`. A plain cancellation is 45: the record does not say whether anyone was already at the airport.

**Diverted and never arrived** starts at 78, alongside the ground and gate components.

## Assumptions worth arguing with

- **Nothing is counted twice.** Departure delay and the airline's delay causes are shown but not scored, because they are inside the arrival delay. Relative delay does not add minutes; it only shifts how the same delay is weighed. Ground time is a surcharge for *where* the waiting happened, and only above normal.
- **Diversions weigh 0.25, not more.** At 0.40, 79% of the daily winners from January to October 2026 were diversions. At 0.25, 42% are, and flights stuck on the ground get their due.
- **Very long delays are treated as equally dreadful.** Past about 12 hours, the other components decide the order. Many passengers will have been rebooked by then, which the data cannot show.
- **The index describes the flight, not each person.** Missed connections are invisible.

## Ranking

- Ranks use unrounded scores, with ties sharing a rank.
- Percentile is the share of that day's ranked flights with a strictly lower score. It is truncated, never rounded up.
- The historical percentile compares against `baselines.json`, frozen so that old reports do not drift. Refreeze with `python -m pipeline baselines <months>` and then rebuild.

## Safety

A diverted flight with no recorded landing may have been an accident. Such flights are counted but never ranked, narrated or given awards. Known incidents can also be listed by hand in `data/reference/exclusions.json`:

```json
{ "2026-01-15": ["XX123-AAA-BBB"] }
```

The reason and source for each listed flight are in [`exclusions.md`](exclusions.md).

The data has no accident flag, so `pipeline/accidents.py` looks at what each aircraft did next. A flight is held when its aircraft

- diverted or went back to the gate, and then did not fly for 3 days, or
- did anything else, and then did not fly for 7.

Flights sharing its number that day, and cancellations of the same aircraft that day, are held with it. Held flights are treated like the ones above: counted, never ranked, narrated or given awards.

In the last days of the newest month, nobody can see what happened next. Diverted and returned flights whose aircraft has not reappeared are held until the following month is published, when `auto` rebuilds the last 7 days. That can change a published winner; the issue number stays.

Held flights that would have made the page are listed with reasons in `data/review/held.json`, which the site does not serve. To release one, add it to `data/reference/cleared.json`, in the same form as the exclusions, and rebuild the month. If a flight is on both lists it stays held.

Before a new month is published, `pipeline/ntsb.py` also downloads the NTSB accident database and matches it by tail number and date. NTSB rarely names the flight, so every flight that aircraft made within a day is held. Once a person adds the right flight to the exclusions, only that one stays held. Cases filed since the last check are applied to days already published.

If the database cannot be downloaded, or does not yet run to 14 days past the end of the month, **the month is not published**. The site keeps its latest reports, and the workflow tries again on its next run. Reading the database needs `mdbtools` (`brew install mdbtools` or `apt-get install mdbtools`). The airline cases are kept in `data/reference/ntsb.json`.

**This does not replace a person.** Holding a flight is not a finding: most are routine maintenance. NTSB leaves out most medical emergencies and security threats. The detector misses aircraft that were repaired quickly, and AeroAPI reports cover one day, so nothing can be seen there. BTS also leaves some accident flights out entirely, such as AS1282 on January 5, 2024. The templates never give a reason for a gate return or diversion.

## Changing it

Edit the config, bump `version`, run the tests, refreeze the baselines and rebuild. If a published winner changes, its issue number stays with the date and the earlier flight is noted in `data/indexes/issues.json`.

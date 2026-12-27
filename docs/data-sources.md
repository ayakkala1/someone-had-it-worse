# Data sources

Checked on December 23, 2026; adsb.lol again on December 27. Prices and terms change; follow the links before relying on them.

## Decision

- **Daily reports: BTS Marketing Carrier On-Time Performance.** It is the only free source found that records schedules, gate times, taxi times, gate returns, diversions and cancellations for nearly every US domestic flight.
- **Live strip: FAA NAS Status.** It is free and needs no key, but it describes airports, not flights.
- **Recent diversions: adsb.lol aircraft tracks.** Free and about two days old, but they show only where aircraft went. They feed two separate pages, diversions and unofficial suspects, and never the daily reports.
- **Months BTS has not published: estimated from the same tracks**, as up to five unofficial suspects a day. An official month replaces them.
- **Yesterday's flights, nationwide, for free: not available.** The site says so instead of pretending. An optional AeroAPI provider can cover roughly one airport a day.

## Comparison

| | BTS | FlightAware AeroAPI | Aviationstack | OpenSky | FAA NAS Status |
|---|---|---|---|---|---|
| Cost | Free | $5 of free use a month on Personal; Standard has a $100 monthly minimum | Free for 100 requests a month; paid from $49.99 a month | Free, credit-limited | Free |
| Coverage | About 22,000 US domestic flights a day | Global | Global | Aircraft seen by volunteer receivers | US airports with active delays |
| Freshness | Monthly, about six weeks after month end | Live | Live | Live positions; flight lists for the previous day or earlier | Live |
| History | Marketing-carrier table from 2018 | From 2011, not on Personal | Sources disagree by plan | Limited query windows | None |
| Limits | Files of about 35 MB | 10 result sets a minute on Personal, 15 records each | Monthly quota | 4,000 credits a day with an account, 400 without | None stated |
| Schedules and delays | Yes | Yes | Yes | **No** | Airport averages only |
| Gate returns | **Yes** | Not as a field we found | No | No | No |
| Public redistribution | US government data | Personal tier is limited to personal and academic purposes | Free plan is a personal licence | Terms not confirmed; check before use | US government data |
| Unattended in CI | Yes | Yes, with a key | Quota too small | Yes, with a key | Yes |

Links: [BTS](https://www.transtats.bts.gov/), [AeroAPI pricing](https://www.flightaware.com/commercial/aeroapi/), [AeroAPI Personal licence, July 2026](https://www.flightaware.com/commercial/aeroapi/AeroAPI_Personal_License_Jul2026_v2.pdf), [Aviationstack pricing](https://aviationstack.com/pricing), [OpenSky REST API](https://openskynetwork.github.io/opensky-api/rest.html), [FAA feed](https://nasstatus.faa.gov/api/airport-status-information).

Not evaluated: FAA SWIM. Access requirements were not confirmed, and it is a messaging feed that would need an always-on consumer, which GitHub Actions is not.

## BTS, in practice

- We use the *marketing* carrier table, because it carries the flight number on the passenger's ticket and includes regional partners. The *reporting* table lists many of those flights under an operator's own number.
- Times are bare local clocks. Scheduled duration plus both scheduled clocks gives the timezone difference, so arrival dates need no timezone database. Guam and Saipan are handled explicitly.
- `FirstDepTime`, `TotalAddGTime` and `LongestAddGTime` describe gate returns. One October row claims 588 minutes away from the gate inside a 366-minute window. Impossible totals fall back to the longest single stint, or are treated as missing.
- The time a flight was cancelled is not recorded, and neither are boarding times, estimate revisions or reasons for a gate return. The site never states them. The *False Hope* award is implemented but never given from BTS data.

## adsb.lol, in practice

[adsb.lol](https://www.adsb.lol/docs/open-data/historical/) posts one file per UTC day, about 3.5 GB, a few hours after the day ends. A US day needs two of them. The licence is the ODbL: credit adsb.lol, and offer any database derived from it on the same terms.

Checked against BTS for October 1, 2026 (17,033 flights in the file's hours):

| Wanted | Result | Used |
|---|---|---|
| Takeoff time | 92.5% of flights matched, median error under a minute | Yes |
| Gate returns | 8 of 65 flagged were real; 142 of 150 missed | **No** |
| Waits of 90 minutes or more | 9 of 45 flagged were real | **No** |

Tracks carry no schedule or destination, so `pipeline/diversions.py` learns each flight number's usual destination from the seven days before and the day after. A flight is listed only if the aircraft then flew on to that destination, or came back to where it started and has flown since.

Using destinations from BTS, this listed 57 diversions on October 1, of which 56 are in BTS, and 21 on October 20, of which 20 are. BTS has 133 and 33 for the same hours, so the page misses many and says so. A rule against flights under 10 minutes and stops under 15 was added after seeing both days; without it the counts were 56 of 63 and 20 of 22. The first live lists then showed a parked aircraft "returning" three times in one night, so a return must also last 20 minutes and climb to 7,000 feet, and repeated returns are dropped.

Diversions are often emergencies, so the page has no scores or jokes. Flights that signalled an emergency, or that are in `exclusions.json`, are left out. A medical emergency that was not signalled can still appear, as a plain diversion.

Regional flights appear under the airline that flew them, because tracks do not name the airline on the ticket.

### Unofficial suspects

`pipeline/suspects.py` lists the flights that seem to have had the worst of each day since the last official month. Tracks have no timetable, so "late" means later than the same flight number on the same route usually lands, in the seven days either side. The Misery Index only orders the list, and is not shown. Cancellations, returns to the gate and long waits before takeoff cannot be seen.

A flight that leaves so late that it would share the sky with the next day's gets another callsign. In the October 2026 records American's letter stands for the thousands (P 0, Q 1000, R 2000, G 3000, so `AAL180Q` is AA1180; 98 of 98 right). United and Delta add a letter to the number (59 of 61). Regional airlines' codes follow no rule we found, so American is overrepresented. Airports with no flights in the newest official month are ignored, because some airlines also fly freight.

Checked against BTS. The method was tuned on October 23 to 31, so only October 17 to 22 is a fair test:

| | October 17 to 22 | October 23 to 31 |
|---|---|---|
| Listed flights | 30 | 45 |
| Really more than three hours late | 29 | 45 |
| In the real top ten | 14 | 27 |
| Real No. 1 was listed | 1 day of 6 | 4 days of 9 |

The miss in the first column, WN4481 on October 20, had been moved to the evening by its airline and left on time.

A flight is held back, with the reason in `data/review/suspects.json`, if it signalled an emergency, is in `exclusions.json`, shares its number with a flight in an [FAA incident statement](https://www.faa.gov/newsroom/statements/accident_incidents) dated that day or the next, or used an aircraft that is in an NTSB case or was then not seen carrying passengers for three days (seven if it was seen again and nothing had gone wrong). A flight that landed somewhere else is also held unless [airport weather records](https://mesonet.agron.iastate.edu/request/download.phtml) show bad weather where it was going: visibility under 3 miles, a ceiling under 1,000 feet, gusts of 30 knots, thunder, snow, ice or heavy rain. Otherwise the cause could be a sick passenger or a fault. Bad weather does not rule those out, so one can still slip through.

Some days are incomplete at the source. When a day has too few aircraft, or a busy hour with under 300 takeoffs, the second copy that adsb.lol posts is merged in. That repaired December 18, 2026. It did not help November 13 (nothing after about 4 pm Eastern) or November 26 (about a quarter of flights after 7 pm), so those days list nobody.

The scheduled workflow runs `python -m pipeline suspects` every six hours, on the tracks the diversions page has already downloaded. A new day appears about two days later, and is built again each day for a week, as more days of tracks show new timetables and aircraft that never flew again. The same run drops days that have become official, and any listed flight since added to `exclusions.json` or named by the FAA.

Nobody reads these lists before they are published. If the FAA statements cannot be read, nothing is updated until the next run. News reports are not searched, so an incident only the press covered stays listed until someone adds it to `exclusions.json`.

To build days by hand, `python -m pipeline tracks <dates>` downloads them and `python -m pipeline suspects <dates>` builds them. A date needs its own day and the next, and is better with seven either side.

The AS11 demonstration (`data/fixtures/demo.json`) is entered by hand for aircraft N468AS, Pacific time. [Alaska's status page](https://www.alaskaair.com/status/11/2026-12-21) gives the schedule (18:33 to 20:46), boarding (21:40), both gate departures (22:20 and 00:15) and the return to the gate. Tracks give the time it was back (23:05), takeoff (00:45), landing (02:17) and stopping in San Jose (02:23).

## AeroAPI, if you want it

The provider is off unless `AEROAPI_KEY` is set **and** `AEROAPI_LICENSE_CONFIRMED=yes`. The second switch exists because a public website may not fit the Personal licence. Read it and decide.

At $0.005 per result set, $5 buys about 1,000 result sets a month, or roughly 500 flights a day. A run stops after 30 result sets unless `AEROAPI_MAX_RESULT_SETS` says otherwise. Its reports are labelled as partial, live at `/report/current`, and never receive an issue number.

**This provider has only been tested against a hand-written sample response.** It has not been run against the live API, because no credentials were available.

## Reference data

| File | Source |
|---|---|
| `airports.json` | [OurAirports](https://ourairports.com/data/), public domain; city names from BTS |
| `land.json`, `states.json` | [Natural Earth](https://www.naturalearthdata.com/), public domain |
| `drive_times.json` | [OSRM](https://project-osrm.org/) over © OpenStreetMap contributors, ODbL. Pairs up to 450 miles; no ferries. OSRM runs slower than most mapping apps, so driving claims err in the airline's favour |
| `baselines.json` | Computed here from 6.5 million flights, January to October 2026 |

## Adding a source

Implement `FlightProvider` in `pipeline/providers/base.py`: return the columns in `pipeline/schema.py`, leave unknown values missing, and describe the population honestly in `coverage()`. Scoring, awards, stories and the frontend do not change. If a source has no data for a date, raise `ProviderUnavailable`. Never return another day.

# Data sources

Checked on December 23, 2026. Prices and terms change; follow the links before relying on them.

## Decision

- **Daily reports: BTS Marketing Carrier On-Time Performance.** It is the only free source found that records schedules, gate times, taxi times, gate returns, diversions and cancellations for nearly every US domestic flight.
- **Live strip: FAA NAS Status.** It is free and needs no key, but it describes airports, not flights.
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

import { useState } from 'react'
import type { Site } from '../App'
import { LiveStrip } from '../components/Reveal'
import { Loading, Notice } from '../components/States'
import { useTitle } from '../hooks'
import type { Airports, Num, Suspect, Suspects } from '../types'
import { getJSON, useLoad } from '../utils/data'
import { airline, cityOnly, clock, dayOffset, fullDate, hm, longDate, monthDay, monthYear } from '../utils/format'
import { Link } from '../utils/router'

/* Estimates, and nobody has looked into why these flights went wrong. State facts, name no winner, make no jokes. */
const at = (m: Num) => m != null && <>{clock(m)}{dayOffset(m) > 0 && <span className="text-dim"> +{dayOffset(m)} day{dayOffset(m) > 1 && 's'}</span>}</>
/** The estimate is not good to the minute, so it is not shown to the minute. */
const about = (m: number) => hm(Math.round(m / 10) * 10)

/** One day's candidates, or why there are none. */
export function SuspectList({ flights, air }: { flights: Suspect[]; air: Airports }) {
  const city = (c: string) => cityOnly(air[c]?.[3]) || c
  const place = (c: string) => <><b className="font-mono">{c}</b> <span className="text-dim">{city(c)}</span></>
  const detour = (f: Suspect) => f.at == null ? null
    : f.at === f.o ? <>Took off at {at(f.first_off ?? f.off)} and came back{f.first_off != null && <>. Another departure left at {at(f.off)}</>}</>
    : <>Took off at {at(f.off)} and landed in {city(f.at)} first</>
  return <>
    {!flights.length && <p className="mt-4 max-w-[62ch] border-t border-steel pt-5 text-dim">The tracks have a gap of several hours on this day, so we list nobody.</p>}
    {flights.length > 0 && <ul className="mt-4 border-t border-steel">
      {flights.map((f) => (
        <li key={`${f.al}${f.fl}${f.o}${f.d}`} className="grid gap-x-8 gap-y-3 border-b border-steel py-5 md:grid-cols-[13rem_1fr_1.4fr]">
          <div><h3 className="sign text-4xl">{f.al} {f.fl}</h3><p className="text-sm text-dim">{airline(f.al)}{f.op !== f.al && `, flown by ${airline(f.op)}`}</p></div>
          <dl className="grid grid-cols-[3.5rem_1fr] content-start gap-y-1"><dt className="text-dim">From</dt><dd>{place(f.o)}</dd><dt className="text-dim">To</dt><dd>{place(f.d)}</dd></dl>
          <div className="space-y-1"><p className="text-lg font-semibold">About {about(f.late)} later than usual</p>
            <p className="text-dim">Usually lands around {clock(Math.round(f.usual_on / 5) * 5)}. Landed at <span className="text-paper">{at(f.on)}</span>.</p>
            {f.at != null && <p className="text-dim">{detour(f)}.</p>}</div>
        </li>
      ))}
    </ul>}
  </>
}

export function SuspectsPage({ site: { air, meta } }: { site: Site }) {
  useTitle('Unofficial suspects | Someone Had It Worse')
  const v = useLoad(() => getJSON<Suspects>('indexes/suspects.json'), [])
  const [picked, pick] = useState<string>()
  if (v.state === 'loading') return <Loading />
  // Once a month is official its reports take over, and the guesses go.
  const days = v.state === 'ready' ? Object.entries(v.data.days).filter(([d]) => d > meta.latest).reverse() : []
  if (v.state === 'error') return <Notice word="Error" title="The list did not load."><p>Reload the page to try again.</p></Notice>
  if (v.state !== 'ready' || !days.length) return <Notice word="No data" title="No suspects at large."><p>Every day we have looked at now has an official report.</p></Notice>
  const months = [...new Set(days.map(([d]) => d.slice(0, 7)))]
  const month = picked ?? months[0]
  return (
    <div className="wrap py-14 sm:py-20">
      <h1 className="section-title">Unofficial suspects</h1>
      <p className="mt-6 max-w-[62ch] text-xl">Official records stop at {longDate(meta.latest)}. Until the next month is published, these are the flights that seem to have had the worst of each day since.</p>
      <p className="mt-4 max-w-[62ch] text-dim">They are estimates from aircraft tracks, and the day’s real unluckiest flight is often not among them. When a month becomes official, its reports replace this list.</p>
      <div role="group" aria-label="Month" className="mt-12 inline-flex flex-wrap border-2 border-paper">
        {months.map((m) => <button key={m} type="button" aria-pressed={m === month} onClick={() => pick(m)} className="sign min-h-11 px-4 text-xl uppercase aria-pressed:bg-paper aria-pressed:text-terminal">{monthYear(`${m}-01`)}</button>)}
      </div>
      {days.filter(([d]) => d.startsWith(month)).map(([date, { flights }]) => (
        <section key={date} className="mt-12 [content-visibility:auto] [contain-intrinsic-size:auto_40rem]">
          <h2 className="text-3xl uppercase sm:text-4xl"><time dateTime={date}>{fullDate(date)}</time></h2>
          <SuspectList flights={flights} air={air} />
        </section>
      ))}
      <section className="mt-14 max-w-[62ch] space-y-4 text-[.9375rem] text-dim">
        <h2 className="text-3xl uppercase text-paper">About this list</h2>
        <p>The tracks come from volunteers at <a href={v.data.source_url} className="text-paper underline underline-offset-4">{v.data.source}</a>. They have no timetables, so we compare each flight with when the same flight number usually lands, in the week before and after. We list up to five a day, most likely first.</p>
        <p>We tested this on six days in October with official records. Of the 30 flights it listed, 29 really were more than ten hours late, and 14 were in the day’s real top ten. The other had been moved to the evening by its airline and left on time. The day’s real unluckiest flight was listed on only one of the six.</p>
        <p>Airlines often give a very late flight a new radio callsign. American’s can be matched to the flight number and most others’ cannot, so American appears here more than it deserves.</p>
        <p>Cancelled flights, long waits at the gate and flights that went back to the gate cannot be seen this way. Flights without a regular time are not compared.</p>
        <p>We leave out flights that signalled an emergency, flights with a reported incident, and flights whose aircraft then stopped flying. If a flight landed somewhere else, we list it only when <a href="https://mesonet.agron.iastate.edu/request/download.phtml" className="text-paper underline underline-offset-4">airport records</a> show bad weather where it was going. The tracks do not say why anything happened, so neither do we. Times are takeoffs and landings, local to each airport.</p>
      </section>
    </div>
  )
}

/** A day the records have not reached, in the place its report will take. The newest one is the front page. */
export function SuspectDay({ date, site: { air, meta }, isHome = false }: { date: string; site: Site; isHome?: boolean }) {
  useTitle(isHome ? 'Someone Had It Worse: Daily Flight Misery Report' : `${longDate(date)} | Someone Had It Worse`)
  const v = useLoad(() => getJSON<Suspects>('indexes/suspects.json'), [])
  if (v.state === 'loading') return <Loading />
  const day = v.state === 'ready' ? v.data.days[date] : undefined
  if (!day) return <Notice word="Delayed" title="That day did not load."><p>Reload the page to try again.</p></Notice>
  return <>
    <div className="wrap pb-14 pt-8 sm:pb-20 sm:pt-10">
      <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-3">
        <h1 className="text-[clamp(2.5rem,7vw,5.25rem)] uppercase">{monthDay(date)}’s unofficial suspects</h1>
        <p className="label bg-amber px-2.5 py-1.5 text-terminal">Estimate</p>
      </div>
      <p className="mb-10 mt-4 max-w-[62ch] text-dim">Official flight records stop at {longDate(meta.latest)}, so this day has no winner yet. {day.flights.length > 0 && 'These are our best guesses from aircraft tracks. '}<Link to="/suspects" className="text-paper underline underline-offset-4">How we guess</Link></p>
      <SuspectList flights={day.flights} air={air} />
    </div>
    {isHome && <LiveStrip air={air} current={meta.current} />}
    {isHome && <aside aria-label="Latest official report" className="border-y border-steel bg-charcoal">
      <div className="wrap flex flex-wrap items-baseline gap-x-8 gap-y-2 py-4">
        <p>The latest official report is for {longDate(meta.latest)}.</p>
        <Link to={`/report/${meta.latest}`} className="font-semibold underline underline-offset-4">See that day’s unluckiest flight</Link>
      </div>
    </aside>}
  </>
}

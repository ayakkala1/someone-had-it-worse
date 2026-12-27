import { useEffect, useMemo, useRef, useState } from 'react'
import { useNarrow } from '../hooks'
import type { Airports, Conditions, Meta, Report } from '../types'
import { addDays, airline, cityOnly, code, delayText, hm, index1, issueNo, localToday, longDate, monthDay } from '../utils/format'
import { getJSON, useLoad } from '../utils/data'
import { Link } from '../utils/router'
import { context, deckLine } from '../utils/story'
import { FlapBoard, type BoardHandle, type BoardRow } from './Flaps'

const KIND = { historical: 'Historical report', completed: 'Completed daily report', live: 'Live report', demonstration: 'The original story' }

export function Reveal({ report, air, isHome }: { report: Report; air: Airports; isHome: boolean }) {
  const f = report.flights[report.winner]
  const narrow = useNarrow()
  const board = useRef<BoardHandle>(null)
  const [done, setDone] = useState(false)
  useEffect(() => setDone(false), [report.date])
  const city = (c: string) => cityOnly(air[c]?.[3]) || c
  const s = report.stats, demo = report.kind === 'demonstration'
  const yesterday = report.date === addDays(localToday(), -1) && !demo

  const rows = useMemo<BoardRow[]>(() => {
    const [big, small] = narrow ? [9, 18] : [12, 24]
    const between = `${city(f.o)} & ${city(f.d)}`
    return [
      { label: 'Flight', text: code(f), cols: big },
      { label: 'Route', text: `${f.o} → ${f.d}`, cols: big },
      { label: 'Airline', text: airline(f.al), cols: small, small: true },
      ...(narrow || between.length > small ? [] : [{ label: 'Between', text: between, cols: small, small: true }]),
      { label: 'Remarks', text: delayText(f), cols: small, small: true, ink: f.cancelled ? 'var(--color-cancelled)' : 'var(--color-delayed)' },
      { label: 'Misery index', text: `${index1(f.misery)}${narrow ? ' /100' : ' / 100'}`, cols: big, ink: 'var(--color-amber)' },
    ]
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [report, narrow])

  return (
    <section className="wrap pb-14 pt-8 sm:pt-10" aria-labelledby="unluckiest">
      <div className="mx-auto md:max-w-[max(46rem,calc((100dvh-16rem)*1.85))]">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-x-8 gap-y-3">
        <h1 id="unluckiest" className="text-[clamp(2.5rem,7vw,5.25rem)] uppercase">{demo ? 'The flight that started it' : `${yesterday ? 'Yesterday' : monthDay(report.date)}’s unluckiest flight`}</h1>
        <p className={`label px-2.5 py-1.5 ${demo ? 'bg-cancelled text-terminal' : 'bg-paper text-terminal'}`}>{KIND[report.kind]}</p>
      </div>
      <FlapBoard ref={board} rows={rows} onDone={() => setDone(true)}
          label={`${code(f)}, ${airline(f.al)}, ${city(f.o)} to ${city(f.d)}. ${delayText(f).toLowerCase()}. Misery index ${index1(f.misery)} out of 100.`} />
      <div className="mt-6 grid gap-6 md:grid-cols-[1.2fr_1fr] md:gap-14">
        <p className="sign text-[clamp(2rem,4.4vw,3.5rem)] font-semibold leading-none">{deckLine(f.deck, context(f, report.date, air))}</p>
        <div className="space-y-3 text-[.9375rem] text-dim">
          {demo ? <>
            <p><strong className="font-semibold text-paper">Not a daily winner. The reason there are any.</strong> This is Issue No. {issueNo(report.issue ?? 1)}, and it belongs to this flight for good.</p>
            <p>Rebuilt by hand from the airline’s status page, public aircraft tracks and one of its passengers. It is scored like every other flight, but it is not an official record.</p>
          </> : <><p><strong className="font-semibold text-paper">{s.analyzed.toLocaleString()} flights analyzed</strong>, on {s.airlines} airlines and {s.airports} airports.{report.issue && ` This one is Issue No. ${issueNo(report.issue)}.`}</p>
          <p>{report.coverage.population}</p></>}
          {isHome && !yesterday && <p>{longDate(report.date)} is the most recent day with complete federal records. Yesterday’s will follow in its own time.</p>}
          <button type="button" className="label min-h-11 text-amber underline underline-offset-4" onClick={() => (done ? (setDone(false), board.current?.replay()) : board.current?.skip())}>{done ? 'Turn the board again' : 'Skip to the result'}</button>
        </div>
      </div>
      </div>
    </section>
  )
}

const HOURS = 3_600_000
/** Airport conditions, never flight claims. Disappears once the snapshot is stale. */
/** The front page stops where the official records do. Say so, and point to what there is since. */
export function SinceThen({ meta }: { meta: Meta }) {
  if (!meta.suspects || meta.suspects <= meta.latest) return null
  return (
    <aside aria-label="Newer days" className="border-y border-steel bg-charcoal">
      <div className="wrap flex flex-wrap items-baseline gap-x-8 gap-y-2 py-4">
        <p>Official records stop at {longDate(meta.latest)}.</p>
        <Link to="/suspects" className="font-semibold underline underline-offset-4">See the unofficial suspects up to {longDate(meta.suspects)}</Link>
      </div>
    </aside>
  )
}

export function LiveStrip({ air, current }: { air: Airports; current: string | null }) {
  const c = useLoad<Conditions>(() => getJSON('live/conditions.json'), [])
  if (c.state !== 'ready') return null
  const age = Date.now() - Date.parse(c.data.fetched)
  if (!(age < 8 * HOURS) || !c.data.rows.length) return null
  return (
    <aside aria-label="Live airport conditions" className="border-y border-steel bg-charcoal">
      <div className="wrap flex flex-wrap items-baseline gap-x-8 gap-y-2 py-4">
        <p className="label flex items-center gap-2 text-amber"><span className="lamp" />Live, FAA, {age < 60_000 * 2 ? 'just now' : `${hm(age / 60_000)} ago`}</p>
        <p className="sr-only">Someone is having it worse right now at these airports:</p>
        <ul className="flex flex-wrap gap-x-8 gap-y-1 font-mono text-sm">
          {c.data.rows.slice(0, 6).map((r, i) => <li key={i}><b title={air[r.airport]?.[2]}>{r.airport}</b> <span className="text-delayed">{r.type.toLowerCase()}</span> <span className="text-dim">{r.detail}</span></li>)}
        </ul>
        {current && <Link to="/report/current" className="font-semibold underline underline-offset-4">Partial report for {monthDay(current)}</Link>}
      </div>
    </aside>
  )
}

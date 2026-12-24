import type { Site } from '../App'
import { AWARD } from '../components/Awards'
import { BoardingPass } from '../components/BoardingPass'
import { FlapWord } from '../components/Flaps'
import { Perspective } from '../components/Perspective'
import { ShareButton } from '../components/ShareDialog'
import { Loading, Notice } from '../components/States'
import { Timeline } from '../components/Timeline'
import { useTitle } from '../hooks'
import { Picto } from '../illustrations/Pictograms'
import type { Flight, Report } from '../types'
import { getFlight, useLoad } from '../utils/data'
import { code, fullDate, index1, longDate, monthYear, pctText, splitId } from '../utils/format'
import { Link } from '../utils/router'
import { context, deckLine } from '../utils/story'

export const COMPONENT: Record<string, string> = {
  delay: 'Arriving late', ground: 'Shut in on the ground', gate_return: 'Going back to the gate', diversion: 'Landing somewhere else',
  overnight: 'Losing the night', revisions: 'Changing estimates', cancelled: 'Cancellation', stranded: 'Never arriving',
}

function verdict(f: Flight): [string, string] {
  const worse = f.worse ?? 0
  const second = worse === 0 ? 'Nobody had a worse day. Our condolences are sincere.' : worse === 1 ? 'Only one flight had a worse day.' : `${worse < 1000 ? 'Only ' : ''}${worse.toLocaleString()} flights had a worse day.`
  if (f.misery < 1) return ['You had a perfectly good flight.', worse > 0 ? `${worse.toLocaleString()} flights had it worse. You may tell people.` : second]
  return [`You had it worse than ${pctText(f.pct!)} of tracked flights that day.`, second]
}

/** Rank on a log ruler, so first and thousandth are both visible. */
function Ruler({ rank, total }: { rank: number; total: number }) {
  const at = (n: number) => (Math.log10(Math.max(n, 1)) / Math.log10(Math.max(total, 10))) * 100
  const ticks = [1, 10, 100, 1000, 10000].filter((t) => t < total * .35)
  const here = at(rank)
  return (
    <div role="img" aria-label={`Ranked ${rank.toLocaleString()} of ${total.toLocaleString()}`} className="relative mt-16 h-20">
      <div className="absolute inset-x-0 top-4 h-1 bg-terminal" />
      {[...ticks, total].map((t) => <div key={t} className={`absolute top-4 ${t === total ? 'text-right' : ''}`} style={t === total ? { right: 0 } : { left: `${at(t)}%` }}><span className={`block h-4 w-[3px] bg-terminal ${t === total ? 'ml-auto' : ''}`} /><span className="font-mono text-xs">{t.toLocaleString()}</span></div>)}
      <div className="absolute -top-9 text-cancelled" style={{ left: `${here}%`, transform: `translateX(${-Math.min(here, 96)}%)` }}><span className="sign whitespace-nowrap text-3xl">You, No. {rank.toLocaleString()}</span></div>
      <span className="absolute top-0 h-8 w-1.5 -translate-x-1/2 bg-cancelled" style={{ left: `${here}%` }} />
    </div>
  )
}

function Score({ f, report }: { f: Flight; report: Report }) {
  const shades = ['bg-cancelled', 'bg-delayed', 'bg-amber', 'bg-ontime', 'bg-faded']
  return (
    <section className="paper on-paper border-b-2 border-terminal py-20">
      <div className="wrap grid gap-14 lg:grid-cols-2 lg:gap-20">
        <div>
          <h2 className="text-5xl uppercase sm:text-6xl">Where {index1(f.misery)} came from</h2>
          {f.parts.length ? <>
            <div className="mt-8 flex h-14 w-full border-2 border-terminal" aria-hidden>{f.parts.map(([k, p], i) => <span key={k} className={shades[i % 5]} style={{ width: `${p}%` }} />)}</div>
            <dl className="mt-4 divide-y divide-terminal/30">{f.parts.map(([k, p], i) => <div key={k} className="flex items-center gap-3 py-2.5"><span className={`h-4 w-4 ${shades[i % 5]}`} /><dt className="flex-1 font-medium">{COMPONENT[k]}</dt><dd className="font-mono font-bold">{p.toFixed(1)}</dd></div>)}</dl>
          </> : <p className="mt-6 max-w-[45ch]">Nowhere. Nothing happened to this flight that the index recognises as suffering.</p>}
          <p className="mt-4 text-sm text-faded">Points out of 100. <Link to="/how-it-works" className="underline underline-offset-4">How the index works</Link>.</p>
        </div>
        <div>
          <h2 className="text-5xl uppercase sm:text-6xl">Against everyone else</h2>
          {f.rank != null && <Ruler rank={f.rank} total={report.stats.ranked} />}
          <p className="mt-6 max-w-[48ch]">The typical flight that day scored {report.stats.median_misery.toFixed(1)}. {f.hist != null && report.kind !== 'demonstration' && `Against all ${report.baseline.flights.toLocaleString()} flights reported from ${monthYear(`${report.baseline.months[0]}-01`)} to ${monthYear(`${report.baseline.months[1]}-01`)}, this one is worse than ${pctText(f.hist)}.`}</p>
        </div>
      </div>
    </section>
  )
}

export function FlightPage({ date, id, site }: { date: string; id: string; site: Site }) {
  const v = useLoad(() => getFlight(date, id), [date, id])
  const { air } = site
  const ok = v.state === 'ready'
  useTitle(ok ? `${code(v.data.flight)}, ${longDate(v.data.report.date)} | Someone Had It Worse` : 'Someone Had It Worse')
  if (v.state === 'loading') return <Loading />
  if (!ok) return (
    <Notice word={v.state === 'missing' ? 'Not found' : 'Delayed'} title={v.state === 'missing' ? 'That flight is not on file.' : 'That flight did not load.'}>
      <p>{v.state === 'missing' ? 'Every flight is kept for about a month. After that, only the ten worst and the award winners remain.' : 'Reload the page to try again.'}</p>
      <p><Link to="/find" className="text-amber underline underline-offset-4">Look up another flight</Link></p>
    </Notice>
  )
  const { flight: f, report: r } = v.data
  // Excluded flights and those with no recorded landing may have been serious: no score, jokes or share button.
  if (f.rank == null || f.pct == null) return (
    <Notice word="Not ranked" title="We do not rank this flight.">
      <p>{code(f)}, {fullDate(r.date)}. Some flights are left out because their record is incomplete, or because something serious may have happened.</p>
      <p><Link to="/find" className="text-amber underline underline-offset-4">Look up another flight</Link></p>
    </Notice>
  )
  const won = r.awards.filter(([, i]) => i === id), demo = r.kind === 'demonstration'
  const [a, b] = demo ? ['This flight is a demonstration.', 'Scored by the real index, ranked against invented company.'] : verdict(f)
  const line = deckLine(f.deck, context(f, r.date, air))
  return <>
    <section className="bg-steel pb-16 pt-10 sm:pb-24" style={{ '--hole': 'var(--color-steel)' } as React.CSSProperties}>
      <div className="wrap">
        <FlapWord text={`${splitId(id)}  ${f.o}→${f.d}`} cols={16} className="max-w-2xl" />
        <p className="mt-5 font-semibold text-dim"><Link to={demo ? '/report/demo' : `/report/${r.date}`} className="underline underline-offset-4">{fullDate(r.date)}</Link>{demo && ', demonstration data'}</p>
        <div className="mt-6 grid items-end gap-x-16 gap-y-8 lg:grid-cols-[1fr_24rem]">
        <h1 className="max-w-[20ch] text-[clamp(2.75rem,7vw,6rem)] uppercase">{a}</h1>
          <div className="max-w-sm"><p className="label mb-2 text-dim">Misery index</p><FlapWord text={index1(f.misery).padStart(4)} cols={4} ink="var(--color-amber)" /><span className="sr-only">{index1(f.misery)} out of 100</span></div>
        </div>
        <p className="mt-4 text-xl sm:text-2xl">{b}</p>
        <div className="mb-14 mt-8"><ShareButton label={f.misery < 1 ? 'Share my good fortune' : 'Share my suffering'} className="btn btn-amber min-h-16 px-8 text-3xl sm:text-4xl" image={{ id, f, air, date: r.date, kind: r.kind, issue: r.winner === id ? r.issue : undefined, total: r.stats.ranked, line }} path={`/flight/${date}/${id}`} /></div>
        <BoardingPass id={id} f={f} air={air} date={r.date} kind={r.kind} issue={r.winner === id ? r.issue : undefined} total={r.stats.ranked} />
        {won.length > 0 && <div className="mt-14"><h2 className="text-4xl uppercase">Decorated for its service</h2>
          <ul className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{won.map(([k, , m]) => <li key={k} className="tag flex items-center gap-5 bg-amber px-5 py-5 text-terminal"><Picto name={k} className="w-12 shrink-0" style={{ '--bg': '#FFB000' } as React.CSSProperties} /><div className="pr-6"><p className="sign text-3xl uppercase">{AWARD[k][0]}</p><p className="mt-1 text-sm font-semibold">{m}</p></div></li>)}</ul></div>}
      </div>
    </section>
    <Score f={f} report={r} />
    <Timeline f={f} date={r.date} air={air} reported={r.winner === id ? r.reported : undefined} demo={demo} title={f.misery < 5 ? 'A series of events' : undefined} />
    <Perspective f={f} date={r.date} air={air} />
  </>
}

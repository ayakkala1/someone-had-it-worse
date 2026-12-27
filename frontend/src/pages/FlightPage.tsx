import type { Site } from '../App'
import { AWARD } from '../components/Awards'
import { BoardingPass } from '../components/BoardingPass'
import { FlapWord } from '../components/Flaps'
import { Perspective } from '../components/Perspective'
import { ShareButton } from '../components/ShareDialog'
import { Score } from '../components/Score'
import { Loading, Notice } from '../components/States'
import { Timeline } from '../components/Timeline'
import { useTitle } from '../hooks'
import { Picto } from '../illustrations/Pictograms'
import type { Flight } from '../types'
import { getFlight, useLoad } from '../utils/data'
import { code, fullDate, index1, longDate, pctText, splitId } from '../utils/format'
import { Link } from '../utils/router'
import { context, deckLine } from '../utils/story'

/** Unranked flights may have been accidents, so the page keeps to the bare record: no score, no jokes, no sharing. */
function verdict(f: Flight): [string, string] {
  if (f.rank == null || f.pct == null) return ['This flight is on file but not ranked.', 'Its record is incomplete, or unusual enough that we would rather not joke about it.']
  const worse = f.worse ?? 0
  const second = worse === 0 ? 'Nobody had a worse day. Our condolences are sincere.' : worse === 1 ? 'Only one flight had a worse day.' : `${worse < 1000 ? 'Only ' : ''}${worse.toLocaleString()} flights had a worse day.`
  if (f.misery < 1) return ['You had a perfectly good flight.', worse > 0 ? `${worse.toLocaleString()} flights had it worse. You may tell people.` : second]
  return [`You had it worse than ${pctText(f.pct)} of tracked flights that day.`, second]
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
  const won = r.awards.filter(([, i]) => i === id)
  const [a, b] = verdict(f)
  const line = deckLine(f.deck, context(f, r.date, air))
  return <>
    <section className="bg-steel pb-16 pt-10 sm:pb-24" style={{ '--hole': 'var(--color-steel)' } as React.CSSProperties}>
      <div className="wrap">
        <FlapWord text={`${splitId(id)}  ${f.o}→${f.d}`} cols={16} className="max-w-2xl" />
        <p className="mt-5 font-semibold text-dim"><Link to={`/report/${r.date}`} className="underline underline-offset-4">{fullDate(r.date)}</Link></p>
        <div className="mt-6 grid items-end gap-x-16 gap-y-8 lg:grid-cols-[1fr_24rem]">
        <h1 className="max-w-[20ch] text-[clamp(2.75rem,7vw,6rem)] uppercase">{a}</h1>
          {f.rank != null && <div className="max-w-sm"><p className="label mb-2 text-dim">Misery index</p><FlapWord text={index1(f.misery).padStart(4)} cols={4} ink="var(--color-amber)" /><span className="sr-only">{index1(f.misery)} out of 100</span></div>}
        </div>
        <p className="mt-4 text-xl sm:text-2xl">{b}</p>
        <div className="mb-14 mt-8">{f.rank != null && <ShareButton label={f.misery < 1 ? 'Share my good fortune' : 'Share my suffering'} className="btn btn-amber min-h-16 px-8 text-3xl sm:text-4xl" image={{ id, f, air, date: r.date, kind: r.kind, issue: r.winner === id ? r.issue : undefined, total: r.stats.ranked, line }} path={`/flight/${date}/${id}`} />}</div>
        <BoardingPass id={id} f={f} air={air} date={r.date} kind={r.kind} issue={r.winner === id ? r.issue : undefined} total={r.stats.ranked} />
        {won.length > 0 && <div className="mt-14"><h2 className="text-4xl uppercase">Decorated for its service</h2>
          <ul className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{won.map(([k, , m]) => <li key={k} className="tag flex items-center gap-5 bg-amber px-5 py-5 text-terminal"><Picto name={k} className="w-12 shrink-0" style={{ '--bg': '#FFB000' } as React.CSSProperties} /><div className="pr-6"><p className="sign text-3xl uppercase">{AWARD[k][0]}</p><p className="mt-1 text-sm font-semibold">{m}</p></div></li>)}</ul></div>}
      </div>
    </section>
    {f.rank != null && <Score f={f} report={r} />}
    <Timeline f={f} date={r.date} air={air} title={f.misery < 5 ? 'A series of events' : undefined} />
    <Perspective f={f} date={r.date} air={air} />
  </>
}

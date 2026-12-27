import type { Site } from '../App'
import { Awards } from '../components/Awards'
import { BoardingPass } from '../components/BoardingPass'
import { Hall } from '../components/Hall'
import { Lookup } from '../components/Lookup'
import { Perspective } from '../components/Perspective'
import { LiveStrip, Reveal, SinceThen } from '../components/Reveal'
import { Score } from '../components/Score'
import { ShareButton } from '../components/ShareDialog'
import { Loading, Notice } from '../components/States'
import { Timeline } from '../components/Timeline'
import { useTitle } from '../hooks'
import { getReport, useLoad } from '../utils/data'
import { code, longDate } from '../utils/format'
import { Link } from '../utils/router'
import { context, deckLine } from '../utils/story'

export function ReportPage({ date, site, isHome = false }: { date: string; site: Site; isHome?: boolean }) {
  const v = useLoad(() => getReport(date), [date])
  const { air, meta } = site
  useTitle(isHome ? 'Someone Had It Worse: Daily Flight Misery Report' : date === 'demo' ? 'AS11, the flight that started it | Someone Had It Worse' : /^\d{4}-/.test(date) ? `${longDate(date)} | Someone Had It Worse` : 'Someone Had It Worse')
  if (v.state === 'loading') return <Loading />
  if (v.state !== 'ready') return (
    <Notice word={v.state === 'missing' ? 'No report' : 'Delayed'} title={v.state === 'missing' ? 'Nothing on file for that day.' : 'That report did not load.'}>
      <p>{v.state === 'missing' ? `Reports run from ${longDate(meta.first)} to ${longDate(meta.latest)}. We do not fill the gaps with other days.` : 'Reload the page to try again.'}</p>
      <p><Link to="/" className="text-amber underline underline-offset-4">See the latest report</Link></p>
    </Notice>
  )
  const r = v.data, id = r.winner, f = r.flights[id], demo = r.kind === 'demonstration', at = demo ? 'demo' : date === 'current' ? 'current' : r.date
  const line = deckLine(f.deck, context(f, r.date, air))
  return <>
    <Reveal report={r} air={air} isHome={isHome} />
    {isHome && <SinceThen meta={meta} />}
    {isHome && <LiveStrip air={air} current={meta.current} />}
    <section className="bg-steel py-16 sm:py-24" style={{ '--hole': 'var(--color-steel)' } as React.CSSProperties} aria-label="The boarding pass">
      <div className="wrap">
        <BoardingPass id={id} f={f} air={air} date={r.date} kind={r.kind} issue={r.issue} total={r.stats.ranked} />
        <div className="mt-10 flex flex-wrap items-center justify-center gap-x-8 gap-y-4">
          <ShareButton image={{ id, f, air, date: r.date, kind: r.kind, issue: r.issue, total: r.stats.ranked, line }} path={`/report/${at}`} />
          {!demo && <Link to={`/flight/${at}/${id}`} className="font-semibold underline underline-offset-4">Read the full report on {code(f)}</Link>}
        </div>
      </div>
    </section>
    <Timeline f={f} date={r.date} air={air} reported={r.reported} demo={demo} />
    {demo && <Score f={f} report={r} dates={site.dates} />}
    <Perspective f={f} date={r.date} air={air} />
    {!demo && <><Awards report={r} /><Hall report={r} air={air} since={meta.first} /></>}
    <Lookup meta={meta} />
  </>
}

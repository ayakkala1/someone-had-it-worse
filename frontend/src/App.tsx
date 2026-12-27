import { lazy, Suspense } from 'react'
import { Loading, Notice } from './components/States'
import { Masthead } from './components/Masthead'
import { Footer } from './components/Footer'
import { ReportPage } from './pages/ReportPage'
import { getAirports, getJSON, getMeta, useLoad } from './utils/data'
import type { DateRow, Meta } from './types'
import { newest, unofficial } from './utils/format'
import { Link, usePath } from './utils/router'

const FlightPage = lazy(() => import('./pages/FlightPage').then((m) => ({ default: m.FlightPage })))
const ArchivePage = lazy(() => import('./pages/ArchivePage').then((m) => ({ default: m.ArchivePage })))
const HowPage = lazy(() => import('./pages/HowPage').then((m) => ({ default: m.HowPage })))
const DiversionsPage = lazy(() => import('./pages/DiversionsPage').then((m) => ({ default: m.DiversionsPage })))
const SuspectsPage = lazy(() => import('./pages/SuspectsPage').then((m) => ({ default: m.SuspectsPage })))
const SuspectDay = lazy(() => import('./pages/SuspectsPage').then((m) => ({ default: m.SuspectDay })))
const FindPage = lazy(() => import('./pages/FindPage').then((m) => ({ default: m.FindPage })))

export interface Site { air: Awaited<ReturnType<typeof getAirports>>; meta: Awaited<ReturnType<typeof getMeta>>; dates: DateRow[] }

export function App() {
  const path = usePath()
  const site = useLoad<Site>(async () => {
    const [air, meta, dates] = await Promise.all([getAirports(), getMeta(), getJSON<DateRow[]>('indexes/dates.json')])
    return { air, meta, dates }
  }, [])
  if (site.state === 'loading') return <Shell date={undefined}><Loading /></Shell>
  if (site.state !== 'ready') return <Shell><Notice word="Delayed" title="The records did not arrive."><p>The site loaded but its data did not. Reloading sometimes helps, which is more than can be said for most delays.</p></Notice></Shell>

  const s = site.data
  const [, page, a, b] = path.split('/')
  const dated = page === 'report' ? a : page === undefined || page === '' ? newest(s.meta) : undefined
  const body = () => {
    if (!page) return unofficial(newest(s.meta), s.meta) ? <SuspectDay key="home" date={newest(s.meta)} site={s} isHome /> : <ReportPage key="home" date={s.meta.latest} site={s} isHome />
    if (page === 'report' && a && unofficial(a, s.meta)) return <SuspectDay key={a} date={a} site={s} />
    if (page === 'report' && a) return <ReportPage key={a} date={a} site={s} />
    if (page === 'flight' && a === 'demo') return <ReportPage key="demo" date="demo" site={s} />     // its company there was invented
    if (page === 'flight' && a && b) return <FlightPage key={path} date={a} id={b} site={s} />
    if (page === 'archive') return <ArchivePage site={s} />
    if (page === 'how-it-works') return <HowPage site={s} />
    if (page === 'diversions') return <DiversionsPage site={s} />
    if (page === 'suspects') return <SuspectsPage site={s} />
    if (page === 'find') return <FindPage site={s} />
    return <Notice word="No gate" title="There is no such gate."><p>The page you want was cancelled, diverted, or never scheduled. <Link to="/" className="text-amber underline">Return to the departure board</Link>.</p></Notice>
  }
  return <Shell date={dated && /^\d{4}-\d\d-\d\d$/.test(dated) ? dated : undefined} dates={s.dates} meta={s.meta}><Suspense fallback={<Loading />}>{body()}</Suspense></Shell>
}

function Shell({ children, date, dates, meta }: { children: React.ReactNode; date?: string; dates?: DateRow[]; meta?: Meta }) {
  return <>
    <a href="#main" className="sr-only z-50 bg-paper p-3 text-terminal focus:not-sr-only focus:absolute">Skip to content</a>
    <Masthead date={date} dates={dates} meta={meta} /><main id="main">{children}</main><Footer />
  </>
}

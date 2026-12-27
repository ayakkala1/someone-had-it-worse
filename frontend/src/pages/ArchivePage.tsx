import { useMemo, useState } from 'react'
import type { Site } from '../App'
import { useTitle } from '../hooks'
import type { DateRow } from '../types'
import { hm, index1, issueNo, longDate, monthYear, passDate, splitId, STATUS_COLOR } from '../utils/format'
import { Link } from '../utils/router'

const ORDERS = ['Newest', 'Most miserable', 'By issue'] as const
type Order = (typeof ORDERS)[number]

function Exhibit({ to, no, id, date, delay, status, misery, original }: { to: string; no: number; id: string; date: string; delay: number | null; status: DateRow[4]; misery?: number; original?: boolean }) {
  const [, o, d] = id.split('-')
  return (
    <li className="[content-visibility:auto] [contain-intrinsic-size:auto_15rem]">
      <Link to={to} className="on-paper paper torn block transition-transform hover:-translate-y-1.5 hover:-rotate-1">
        <span className={`flex justify-between px-5 py-2 ${original ? 'bg-cancelled' : 'bg-amber'}`}><span className="sign text-2xl">No. {issueNo(no)}</span><span className="sign text-2xl">{splitId(id)}</span></span>
        <span className="block px-5 pb-4 pt-3">
          <span className="sign flex items-center justify-between text-[3.25rem]">{o}<span className="mx-3 h-0 flex-1 border-t-4 border-dotted border-terminal" />{d}</span>
          <span className="mt-3 flex items-end justify-between border-t border-dashed border-terminal pt-3">
            <span><span className="block font-mono text-xs">{passDate(date)}</span><span className="label mt-1 flex items-center gap-1.5"><span className="lamp" style={{ color: STATUS_COLOR[status], boxShadow: 'none' }} />{original ? 'The original' : delay == null ? status : `${hm(delay)} late`}</span></span>
            <span className="sign text-4xl">{misery == null ? 'Story' : index1(misery)}</span>
          </span>
        </span>
      </Link>
    </li>
  )
}

export function ArchivePage({ site }: { site: Site }) {
  useTitle('The museum | Someone Had It Worse')
  const [order, setOrder] = useState<Order>('Newest')
  const groups = useMemo(() => {
    const rows = [...site.dates]
    if (order === 'Most miserable') return [['The permanent collection, in order of suffering', rows.sort((a, b) => b[5] - a[5])]] as [string, DateRow[]][]
    if (order === 'By issue') return [['The permanent collection, in order of issue', rows.sort((a, b) => a[1] - b[1])]] as [string, DateRow[]][]
    const m = new Map<string, DateRow[]>()
    for (const r of rows.reverse()) { const k = monthYear(r[0]); m.set(k, [...(m.get(k) ?? []), r]) }
    return [...m]
  }, [site.dates, order])
  return (
    <div className="wrap py-14 sm:py-20">
      <h1 className="section-title">A museum of extraordinarily unfortunate flights</h1>
      <p className="mt-6 max-w-[60ch] text-dim">Every daily winner is issued one numbered boarding pass, permanently. {site.dates.length} are on display. Admission is free. Please do not touch the delays.</p>
      <section className="mt-12 grid items-center gap-8 border-y border-steel py-10 md:grid-cols-[20rem_1fr] md:gap-14" aria-labelledby="first">
        <ul><Exhibit to="/report/demo" no={1} id="AS11-SEA-SJC" date="2026-12-21" delay={null} status="DELAYED" original /></ul>
        <div className="max-w-[55ch]"><h2 id="first" className="text-4xl uppercase sm:text-5xl">The one that started it</h2><p className="mt-4 text-dim">No. 001 belongs to Alaska Airlines 11, Seattle to San Jose, on December 21, 2026. It was never entered for a prize. It was five and a half hours late, went back to the gate once, and is the reason this museum exists. Somebody still had it worse. The other exhibits are about them.</p></div>
      </section>
      {site.meta.suspects && site.meta.suspects > site.meta.latest && <p className="mt-10">Looking for something after {longDate(site.meta.latest)}? <Link to="/suspects" className="font-semibold underline underline-offset-4">See the unofficial suspects</Link>.</p>}
      <div role="group" aria-label="Order" className="mt-12 inline-flex flex-wrap border-2 border-paper">
        {ORDERS.map((o) => <button key={o} type="button" aria-pressed={order === o} onClick={() => setOrder(o)} className="sign min-h-11 px-4 text-xl uppercase aria-pressed:bg-paper aria-pressed:text-terminal">{o}</button>)}
      </div>
      {groups.map(([title, rows]) => (
        <section key={title} className="mt-12"><h2 className="text-4xl uppercase">{title}</h2>
          <ul className="mt-6 grid gap-6 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">{rows.map(([date, no, id, delay, status, misery]) => <Exhibit key={date} to={`/report/${date}`} no={no} id={id} date={date} delay={delay} status={status} misery={misery} />)}</ul>
        </section>
      ))}
      <p className="mt-14 text-sm text-dim">Collection begins {longDate(site.meta.first)}. Numbers are never reassigned.</p>
    </div>
  )
}

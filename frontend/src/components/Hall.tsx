import { useState } from 'react'
import type { Airports, HallRow, Report } from '../types'
import { getJSON, NotFound, useLoad } from '../utils/data'
import { addDays, cityOnly, hm, index1, longDate, monthDay, splitId, STATUS_COLOR } from '../utils/format'
import { Link } from '../utils/router'

type Period = 'Daily' | 'Weekly' | 'Monthly' | 'All-time'
const PERIODS: Period[] = ['Daily', 'Weekly', 'Monthly', 'All-time']
const month = (m: string) => getJSON<Record<string, HallRow[]>>(`indexes/halls/${m}.json`).catch((e) => { if (e instanceof NotFound) return {} as Record<string, HallRow[]>; throw e })

/** A period's ten worst are always among its days' ten worst, so merging daily halls is exact. */
async function rows(report: Report, p: Period): Promise<HallRow[]> {
  if (p === 'Daily') return report.hall
  if (p === 'All-time') return (await getJSON<HallRow[]>('indexes/alltime.json')).slice(0, 10)
  const from = p === 'Weekly' ? addDays(report.date, -6) : `${report.date.slice(0, 7)}-01`
  const files = await Promise.all([...new Set([from.slice(0, 7), report.date.slice(0, 7)])].map(month))
  return files.flatMap((h) => Object.entries(h)).filter(([d]) => d >= from && d <= report.date).flatMap(([, r]) => r).sort((a, b) => b[6] - a[6]).slice(0, 10)
}

export function Hall({ report, air, since }: { report: Report; air: Airports; since?: string }) {
  const [p, setP] = useState<Period>('Daily')
  const demo = report.kind === 'demonstration'
  const v = useLoad(() => rows(report, p), [report.date, report.kind, p])
  const span = p === 'Daily' ? longDate(report.date) : p === 'Weekly' ? `${monthDay(addDays(report.date, -6))} to ${monthDay(report.date)}` : p === 'Monthly' ? `${monthDay(`${report.date.slice(0, 7)}-01`)} to ${monthDay(report.date)}` : since ? `Since ${longDate(since)}` : ''
  const city = (c: string) => cityOnly(air[c]?.[3]) || c
  return (
    <section className="on-amber bg-amber py-20 text-terminal sm:py-28">
      <div className="wrap">
        <div className="flex flex-wrap items-end justify-between gap-6">
          <h2 className="section-title">The Hall of Misery</h2>
          {!demo && <div role="group" aria-label="Period" className="flex border-[3px] border-terminal">
            {PERIODS.map((x) => <button key={x} type="button" aria-pressed={p === x} onClick={() => setP(x)} className="sign min-h-11 px-3 text-xl uppercase aria-pressed:bg-terminal aria-pressed:text-amber sm:px-4 sm:text-2xl">{x}</button>)}
          </div>}
        </div>
        <p className="mt-4 font-semibold">{span}</p>
        <div className="mt-6 bg-terminal text-paper">
          <table className="w-full border-collapse text-left" aria-busy={v.state === 'loading'}>
            <thead className="label border-b-2 border-amber text-amber"><tr>
              <th className="py-3 pl-3 sm:pl-6"><span className="sr-only">Rank</span>#</th><th className="px-2">Flight</th><th className="hidden px-2 md:table-cell">Origin</th><th className="hidden px-2 md:table-cell">Destination</th><th className="px-2 md:hidden">Route</th><th className="hidden px-2 sm:table-cell">Delay</th><th className="hidden px-2 lg:table-cell">Status</th><th className="py-3 pr-3 text-right sm:pr-6">Index</th>
            </tr></thead>
            <tbody>
              {v.state === 'ready' && v.data.map(([id, date, o, d, delay, st, m], i) => (
                <tr key={date + id} className="rowlink border-b border-steel">
                  <td className="w-10 py-3.5 pl-3 font-mono text-dim sm:w-16 sm:pl-6">{i + 1}</td>
                  <td className="px-2"><Link to={`/flight/${demo ? 'demo' : date}/${id}`} className="sign whitespace-nowrap text-[1.625rem] after:absolute after:inset-0 sm:text-4xl">{splitId(id)}</Link>{p !== 'Daily' && <span className="block text-xs text-dim">{monthDay(date)}</span>}</td>
                  <td className="hidden px-2 md:table-cell"><b className="font-mono">{o}</b> <span className="text-dim">{city(o)}</span></td><td className="hidden px-2 md:table-cell"><b className="font-mono">{d}</b> <span className="text-dim">{city(d)}</span></td>
                  <td className="px-2 font-mono text-sm md:hidden">{o}→{d}<span className="block text-xs sm:hidden" style={{ color: STATUS_COLOR[st] }}>{delay == null ? st.toLowerCase() : hm(delay)}</span></td>
                  <td className="hidden whitespace-nowrap px-2 font-mono sm:table-cell">{delay == null ? 'None' : hm(delay)}</td>
                  <td className="hidden px-2 lg:table-cell"><span className="label flex items-center gap-2" style={{ color: STATUS_COLOR[st] }}><span className="lamp" />{st}</span></td>
                  <td className="sign pr-3 text-right text-[1.625rem] tabular-nums text-amber sm:pr-6 sm:text-4xl">{index1(m)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {v.state === 'error' && <p className="p-6">The rankings did not load. Try another period.</p>}
        </div>
      </div>
    </section>
  )
}

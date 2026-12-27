import type { DateRow, Meta } from '../types'
import { addDays, longDate, unofficial } from '../utils/format'
import { Link, usePath } from '../utils/router'

const Arrow = ({ d }: { d: 'l' | 'r' }) => <svg viewBox="0 0 24 24" className="h-6 w-6" aria-hidden><path d={d === 'l' ? 'M11 3 2 12l9 9v-6h11V9H11z' : 'm13 3 9 9-9 9v-6H2V9h11z'} fill="currentColor" /></svg>

export function Masthead({ date, dates, meta }: { date?: string; dates?: DateRow[]; meta?: Meta }) {
  const has = (d: string) => dates?.some((r) => r[0] === d) || (meta && unofficial(d, meta))
  const prev = date && addDays(date, -1), next = date && addDays(date, 1)
  const step = (d: string | undefined, dir: 'l' | 'r', word: string) => d && has(d)
    ? <Link to={`/report/${d}`} aria-label={`${word} day, ${longDate(d)}`} className="grid h-11 w-11 place-items-center hover:bg-terminal hover:text-amber"><Arrow d={dir} /></Link>
    : <span className="grid h-11 w-11 place-items-center opacity-25" aria-hidden><Arrow d={dir} /></span>
  const path = usePath()
  const nav = (to: string, t: string) => <Link to={to} aria-current={path === to ? 'page' : undefined} className="flex min-h-11 items-center border-b-4 border-transparent hover:border-terminal aria-[current]:border-terminal">{t}</Link>
  return (
    <header className="on-amber bg-amber text-terminal">
      <div className="wrap flex flex-wrap items-center justify-between gap-x-6 pt-2 lg:flex-nowrap lg:py-1">
        <Link to="/" className="flex min-h-11 flex-wrap items-baseline gap-x-4 py-1">
          <span className="sign text-[1.875rem] uppercase sm:text-4xl">Someone had it worse</span>
          <span className="label hidden 2xl:inline">Daily Flight Misery Report</span>
        </Link>
        {date && <div className="flex w-full items-center justify-between sm:w-auto" role="group" aria-label="Report date">
          {step(prev, 'l', 'Previous')}<time dateTime={date} className="sign min-w-28 text-center text-xl uppercase sm:min-w-44 sm:text-2xl"><span className="sm:hidden">{longDate(date).replace(/^(\w{3})\w*/, '$1')}</span><span className="hidden sm:inline">{longDate(date)}</span></time>{step(next, 'r', 'Next')}
        </div>}
        <nav aria-label="Main" className="sign flex w-full justify-between gap-6 text-xl uppercase sm:w-auto sm:justify-start sm:text-2xl">
          {nav('/archive', 'Archive')}{nav('/diversions', 'Diversions')}{nav('/find', 'Find my flight')}{nav('/how-it-works', 'How it works')}
        </nav>
      </div>
    </header>
  )
}

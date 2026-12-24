import { useState, type FormEvent } from 'react'
import type { Flight, Meta } from '../types'
import { findFlights } from '../utils/data'
import { AIRLINES, delayText, index1, longDate, status, STATUS_COLOR } from '../utils/format'
import { Link, navigate } from '../utils/router'

type Result = { state: 'idle' | 'busy' } | { state: 'error'; text: string } | { state: 'many'; date: string; legs: [string, Flight][] }

export function Lookup({ meta, heading: H = 'h2' }: { meta: Meta; heading?: 'h1' | 'h2' }) {
  const days = meta.lookup, last = days.at(-1), first = days[0]
  const [num, setNum] = useState('')
  const [date, setDate] = useState(last ?? '')
  const [r, setR] = useState<Result>({ state: 'idle' })

  async function find(e: FormEvent) {
    e.preventDefault()
    const m = /^([A-Z][A-Z0-9]|[0-9][A-Z])0*(\d{1,4})$/.exec(num.toUpperCase().replace(/[^A-Z0-9]/g, ''))
    if (!m) return setR({ state: 'error', text: 'That does not look like a flight number. Try the two-character airline code and the number, like AS 11.' })
    if (!days.includes(date)) return setR({ state: 'error', text: `Every-flight records are kept from ${longDate(first)} to ${longDate(last!)}. Your suffering may be real, but we cannot rank it yet.` })
    setR({ state: 'busy' })
    try {
      const legs = await findFlights(date, m[1], +m[2])
      if (legs.length === 1) return navigate(`/flight/${date}/${legs[0][0]}`)
      setR(legs.length ? { state: 'many', date, legs: legs.sort((a, b) => a[1].sched_dep - b[1].sched_dep) } : { state: 'error', text: `No ${AIRLINES[m[1]] ?? m[1]} ${m[2]} on file for ${longDate(date)}. Only domestic flights are reported.` })
    } catch {
      setR({ state: 'error', text: AIRLINES[m[1]] ? `No ${AIRLINES[m[1]]} ${m[2]} on file for ${longDate(date)}. Only domestic flights are reported.` : `${m[1]} is not an airline that files these records.` })
    }
  }
  const input = 'sign w-full min-w-0 border-0 border-b-4 border-terminal bg-transparent py-1 text-[2.75rem] uppercase outline-offset-4 placeholder:text-terminal/30 sm:text-6xl'
  return (
    <section id="find" className="wrap py-20 sm:py-28">
      <div className="paper on-paper tag px-6 py-10 sm:px-14 sm:py-14">
        <H className="section-title">How unlucky were you?</H>
        <p className="mt-4 max-w-[52ch]">Give us the flight number and the date. We will tell you, with some precision, how many flights had it worse.</p>
        {last ? (
          <form onSubmit={find} className="mt-10 grid gap-8 md:grid-cols-[1fr_1.35fr_auto] md:items-end">
            <label><span className="label text-faded">Flight number</span><input className={input} value={num} onChange={(e) => setNum(e.target.value)} placeholder="UA 5262" autoComplete="off" autoCapitalize="characters" spellCheck={false} required maxLength={9} /></label>
            <label><span className="label text-faded">Date of departure</span><input type="date" className={input} value={date} min={first} max={last} onChange={(e) => setDate(e.target.value)} required /></label>
            <button className="btn min-h-16 text-2xl" disabled={r.state === 'busy'}>{r.state === 'busy' ? 'Looking' : 'Find it'}</button>
          </form>
        ) : <p className="mt-8 font-semibold">The every-flight lookup has not been built on this copy of the site.</p>}
        <div role="status" className="mb-4 mt-6 min-h-7">
          {r.state === 'error' && <p className="max-w-[60ch] font-semibold">{r.text}</p>}
          {r.state === 'many' && <><p className="font-semibold">That number covered {r.legs.length} flights that day. Which one was yours?</p>
            <ul className="mt-3 border-t-2 border-terminal">{r.legs.map(([id, f]) => <li key={id} className="border-b border-terminal/40"><Link to={`/flight/${r.date}/${id}`} className="grid min-h-14 grid-cols-[1fr_auto] items-center gap-x-4 py-2 hover:bg-terminal/10 sm:grid-cols-[14rem_1fr_auto]"><span className="sign text-3xl">{f.o} → {f.d}</span><span className="label order-last col-span-2 flex items-center gap-2 sm:order-none sm:col-span-1"><span style={{ color: STATUS_COLOR[status(f)] }}><span className="lamp" style={{ boxShadow: 'none' }} /></span>{delayText(f)}</span>{f.rank != null ? <span className="sign text-3xl">{index1(f.misery)}</span> : <span className="label">Not ranked</span>}</Link></li>)}</ul></>}
        </div>
        {last && <p className="text-sm text-faded">Every flight is on file from {longDate(first)} to {longDate(last)}. Before that, only the winners and losers.</p>}
      </div>
    </section>
  )
}

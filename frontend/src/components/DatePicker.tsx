import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { flushSync } from 'react-dom'
import { addDays, addMonths, fullDate, longDate, monthYear } from '../utils/format'
import { Link } from '../utils/router'

export const Arrow = ({ d }: { d: 'l' | 'r' }) => <svg viewBox="0 0 24 24" className="h-6 w-6" aria-hidden><path d={d === 'l' ? 'M11 3 2 12l9 9v-6h11V9H11z' : 'm13 3 9 9-9 9v-6H2V9h11z'} fill="currentColor" /></svg>

/** `latest` is the last day with official records. Days after it have only estimates. */
interface Range { min: string; max: string; latest: string; has: (d: string) => boolean }
const Official = ({ className = '' }: { className?: string }) => <svg viewBox="0 0 12 9" className={`h-2 w-[.6875rem] ${className}`} aria-hidden><path d="M4.500 9 0 4.700l2-2 2.500 2.400L10 0l2 1.900z" fill="currentColor" /></svg>
const KEYS: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 }
const clamp = (d: string, { min, max }: Range) => (d < min ? min : d > max ? max : d)

/** The date in the masthead, which opens a calendar of every day there is a page for. */
export function DatePicker({ date, ...range }: { date: string } & Range) {
  const [at, setAt] = useState<string>()     // the day the keyboard is on; the calendar is open while there is one
  const root = useRef<HTMLDivElement>(null), button = useRef<HTMLButtonElement>(null)
  const open = !!at
  const close = () => { setAt(undefined); button.current?.focus({ preventScroll: true }) }

  useEffect(() => {
    if (!open) return
    root.current?.querySelector<HTMLElement>('[data-day][tabindex="0"]')?.focus({ preventScroll: true })
    const outside = (e: PointerEvent) => { if (!root.current?.contains(e.target as Node)) setAt(undefined) }
    const escape = (e: globalThis.KeyboardEvent) => { if (e.key === 'Escape') close() }
    document.addEventListener('pointerdown', outside); document.addEventListener('keydown', escape)
    return () => { document.removeEventListener('pointerdown', outside); document.removeEventListener('keydown', escape) }
  }, [open])

  return (
    <div ref={root} className="relative" onBlur={(e) => { if (e.relatedTarget && !root.current?.contains(e.relatedTarget)) setAt(undefined) }}>
      <button ref={button} type="button" aria-haspopup="dialog" aria-expanded={open} aria-label={`${longDate(date)}. Pick another date`} onClick={() => setAt(open ? undefined : clamp(date, range))}
        className="sign flex min-h-11 min-w-28 items-center whitespace-nowrap justify-center gap-2 px-2 text-xl uppercase hover:bg-terminal hover:text-amber aria-expanded:bg-terminal aria-expanded:text-amber sm:min-w-44 sm:text-2xl">
        <time dateTime={date}><span className="sm:hidden">{longDate(date).replace(/^(\w{3})\w*/, '$1')}</span><span className="hidden sm:inline">{longDate(date)}</span></time>
        <svg viewBox="0 0 12 8" className="h-2 w-3" aria-hidden><path d={open ? 'M0 8 6 0l6 8z' : 'm0 0 6 8 6-8z'} fill="currentColor" /></svg>
      </button>
      {at && <div role="dialog" aria-label="Pick a date" className="absolute left-1/2 top-full z-40 w-[21.5rem] max-w-[92vw] -translate-x-1/2 border-4 border-terminal bg-amber p-3 text-terminal shadow-[0_1.5rem_3rem_#000a]">
        <Calendar at={at} date={date} range={range} move={setAt} onPick={close} />
      </div>}
    </div>
  )
}

export function Calendar({ at, date, range, move, onPick }: { at: string; date: string; range: Range; move: (d: string) => void; onPick: () => void }) {
  const grid = useRef<HTMLDivElement>(null)
  const { min, max, latest, has } = range
  const first = `${at.slice(0, 7)}-01`
  const blanks = new Date(`${first}T00:00:00Z`).getUTCDay()
  const days = Array.from({ length: 31 }, (_, i) => addDays(first, i)).filter((d) => d.slice(0, 7) === at.slice(0, 7))

  function key(e: KeyboardEvent) {
    const n = KEYS[e.key]
    let to = n ? addDays(at, n) : e.key === 'PageUp' ? addMonths(at, -1) : e.key === 'PageDown' ? addMonths(at, 1) : e.key === 'Home' ? days[0] : e.key === 'End' ? days.at(-1)! : ''
    if (!to || e.metaKey || e.ctrlKey || e.altKey) return
    e.preventDefault()
    if (n) { while (to >= min && to <= max && !has(to)) to = addDays(to, n) } else to = clamp(to, range)
    if (!has(to)) return
    flushSync(() => move(to))
    grid.current?.querySelector<HTMLElement>(`[data-day="${to}"]`)?.focus()
  }
  const turn = (n: 1 | -1) => {
    const off = n < 0 ? first <= min : days.at(-1)! >= max
    return <button type="button" disabled={off} aria-label={n < 0 ? 'Previous month' : 'Next month'} onClick={() => move(clamp(addMonths(at, n), range))}
      className="grid h-11 w-11 place-items-center enabled:hover:bg-terminal enabled:hover:text-amber disabled:cursor-default disabled:opacity-25"><Arrow d={n < 0 ? 'l' : 'r'} /></button>
  }
  return <>
    <div className="flex items-center justify-between border-b-4 border-terminal pb-2">{turn(-1)}<p aria-live="polite" className="sign text-3xl uppercase">{monthYear(first)}</p>{turn(1)}</div>
    <div className="label mt-3 grid grid-cols-7 text-center" aria-hidden>{['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa'].map((d) => <span key={d}>{d}</span>)}</div>
    <div ref={grid} onKeyDown={key} className="sign mt-1 grid grid-cols-7 text-2xl">
      {days.map((d, i) => {
        const day = +d.slice(8), style = i ? undefined : { gridColumnStart: blanks + 1 }
        return has(d)
          ? <Link key={d} to={`/report/${d}`} data-day={d} tabIndex={d === at ? 0 : -1} style={style} aria-label={`${fullDate(d)}, ${d <= latest ? 'official' : 'unofficial'}`} aria-current={d === date ? 'date' : undefined}
              onClick={(e) => { if (!(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey)) onPick() }}
              className="relative grid h-11 place-items-center hover:bg-terminal hover:text-amber focus-visible:-outline-offset-3 aria-[current]:bg-terminal aria-[current]:text-amber">{day}{d <= latest && <Official className="absolute bottom-[.1875rem]" />}</Link>
          : <span key={d} style={style} className="grid h-11 place-items-center opacity-25" aria-hidden>{day}</span>
      })}
    </div>
    <p className="label mt-3 flex items-center justify-between border-t-4 border-terminal pt-3"><span className="flex items-center gap-1.5"><Official />Official</span><span>No check: unofficial</span></p>
  </>
}

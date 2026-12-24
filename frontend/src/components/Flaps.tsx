import { useEffect, useImperativeHandle, useRef, useState, type CSSProperties, type Ref } from 'react'
import { setCell, turnCell } from '../animations/flap'
import { useReducedMotion, useSeen } from '../hooks'

const fit = (text: string, cols: number) => text.toUpperCase().slice(0, cols).padEnd(cols)

function Cell({ c, small }: { c: string; small?: boolean }) {
  const arrow = c === '→' ? 'arrow' : ''
  return (
    <span className={`flap ${small ? 'small' : ''}`} data-c={c}>
      <i className={`t ${arrow}`}><b>{c}</b></i><i className={`u ${arrow}`}><b>{c}</b></i>
      <i className="t m"><b /></i><i className="u m"><b /></i>
    </span>
  )
}

export function FlapRow({ text, cols, small, ink, style, className = '' }: { text: string; cols: number; small?: boolean; ink?: string; style?: CSSProperties; className?: string }) {
  return (
    <span className={`flaps ${className}`} aria-hidden style={{ '--cols': cols, '--ink': ink, ...style } as CSSProperties}>
      {[...fit(text, cols)].map((c, i) => <Cell key={i} c={c} small={small} />)}
    </span>
  )
}

export interface BoardRow { label: string; text: string; cols: number; small?: boolean; ink?: string }
export interface BoardHandle { skip: () => void; replay: () => void }

/** The large board. Rows settle top to bottom so the index arrives last. */
export function FlapBoard({ rows, label, onDone, ref }: { rows: BoardRow[]; label: string; onDone?: () => void; ref?: Ref<BoardHandle> }) {
  const root = useRef<HTMLDivElement>(null)
  const ctl = useRef<AbortController>(undefined)
  const reduced = useReducedMotion()
  const [run, setRun] = useState(0)
  const key = rows.map((r) => fit(r.text, r.cols)).join('|')

  useImperativeHandle(ref, () => ({ skip: () => ctl.current?.abort(), replay: () => setRun((n) => n + 1) }), [])

  useEffect(() => {
    const c = (ctl.current = new AbortController())
    const lines = [...root.current!.querySelectorAll<HTMLElement>('.flaps')].map((l) => [...l.querySelectorAll<HTMLElement>('.flap')])
    const want = lines.map((l, r) => l.map((_, i) => fit(rows[r].text, rows[r].cols)[i]))
    const settle = () => lines.forEach((l, r) => l.forEach((el, i) => setCell(el, want[r][i])))
    let live = true
    const finish = () => { if (live) onDone?.() }
    if (reduced || document.hidden) { settle(); finish(); return }
    const turning = lines.flatMap((l, r) => l.map((el, i) => {
      setCell(el, ' ')
      const blank = want[r][i] === ' '
      // Blanks flutter once or twice; letters spin longer, the later rows longest.
      return turnCell(el, want[r][i], blank ? (i % 3 === 0 ? 2 : 0) : 4 + r + (i % 3), 80 + r * 230 + i * 18, c.signal)
    }))
    const late = setTimeout(() => c.abort(), 4500)      // a throttled tab must still end on the truth
    Promise.all(turning).then(() => { clearTimeout(late); finish() })
    return () => { live = false; clearTimeout(late); c.abort() }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, reduced, run])

  return (
    <div ref={root} role="img" aria-label={label} className="board grid gap-[clamp(6px,1vw,14px)] p-[clamp(10px,2vw,28px)]">
      {rows.map((r) => (
        <div key={r.label} className="grid items-center gap-x-6 gap-y-1 md:grid-cols-[6.5rem_1fr]">
          <span aria-hidden className="label text-dim">{r.label}</span>
          <FlapRow text={r.text} cols={r.cols} small={r.small} ink={r.ink} />
        </div>
      ))}
    </div>
  )
}

/** A short row that turns over when first seen, and again when `turnKey` changes. */
export function FlapWord({ text, cols, ink, turnKey, className }: { text: string; cols: number; ink?: string; turnKey?: unknown; className?: string }) {
  const [ref, seen] = useSeen<HTMLSpanElement>()
  const reduced = useReducedMotion()
  useEffect(() => {
    if (!seen || reduced || document.hidden) return
    const c = new AbortController()
    const cells = [...ref.current!.querySelectorAll<HTMLElement>('.flap')]
    const want = fit(text, cols)
    cells.forEach((el, i) => { setCell(el, ' '); void turnCell(el, want[i], want[i] === ' ' ? 0 : 3, i * 30, c.signal) })
    return () => c.abort()
  }, [seen, reduced, text, cols, turnKey, ref])
  return <span ref={ref} className={`block ${className ?? ''}`}><FlapRow text={text} cols={cols} ink={ink} small style={{ '--gap': '2px' } as CSSProperties} /></span>
}

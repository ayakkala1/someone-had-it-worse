import { motion } from 'motion/react'
import type { ReactNode } from 'react'
import { useReducedMotion, useSeen } from '../hooks'
import type { Flight } from '../types'
import { clock, groundMin, hm, weekday } from '../utils/format'
import { SIDE_PLANE } from './Pictograms'

/** Small infographics. Bars and scales are drawn from the flight's own numbers. */
const Plane = ({ x, y, s = 1, flip }: { x: number; y: number; s?: number; flip?: boolean }) =>
  <path d={SIDE_PLANE} fill="currentColor" transform={`translate(${x} ${y}) scale(${flip ? -s : s} ${s}) translate(${flip ? -72 : 0} 0)`} />
const T = ({ x, y, children, anchor = 'start', size = 17, sign }: { x: number; y: number; children: ReactNode; anchor?: 'start' | 'end' | 'middle'; size?: number; sign?: boolean }) =>
  <text x={x} y={y} textAnchor={anchor} fill="currentColor" fontFamily={sign ? 'Sign' : 'Archivo'} fontWeight={sign ? 800 : 600} fontSize={size}>{children}</text>

function Bars({ rows, go }: { rows: [label: string, minutes: number, solid: boolean][]; go: boolean }) {
  const max = Math.max(...rows.map((r) => r[1]))
  return <>{rows.map(([l, m, solid], i) => {
    const y = 40 + i * 110, w = Math.max((m / max) * 470, 3)
    return <g key={l}>
      <T x={5} y={y}>{l}</T><T x={475} y={y} anchor="end" size={24} sign>{hm(m)}</T>
      <motion.rect x="5" y={y + 12} height="46" fill={solid ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="3" initial={false} animate={{ width: go ? w : 0 }} transition={{ duration: .9, delay: i * .25, ease: [.2, .8, .2, 1] }} />
    </g>
  })}</>
}

function Clock({ x, m, label }: { x: number; m: number; label: string }) {
  const a = ((m % 720) / 720) * 360, b = ((m % 60) / 60) * 360
  return <g transform={`translate(${x} 125)`}>
    <circle r="88" fill="none" stroke="currentColor" strokeWidth="7" />
    {Array.from({ length: 12 }, (_, i) => <path key={i} d={`M0 -${i % 3 ? 74 : 68}V-80`} stroke="currentColor" strokeWidth={i % 3 ? 3 : 7} transform={`rotate(${i * 30})`} />)}
    <path d="M0 10V-46" stroke="currentColor" strokeWidth="9" transform={`rotate(${a})`} /><path d="M0 14V-66" stroke="currentColor" strokeWidth="5" transform={`rotate(${b})`} />
    <T x={0} y={124} anchor="middle">{label}</T>
  </g>
}

export function Art({ kind, f, date, params }: { kind: string; f: Flight; date: string; params: string[] }) {
  const [ref, seen] = useSeen<HTMLDivElement>()
  const reduced = useReducedMotion()
  const go = seen || reduced
  const journey = (f.sched_elapsed ?? 0) + (f.arr_delay ?? 0)
  const grow = { initial: false as const, animate: { pathLength: go ? 1 : 0 }, transition: { duration: 1.2, ease: 'easeInOut' as const } }
  const draw: Record<string, () => ReactNode> = {
    ratio: () => <Bars go={go} rows={[['On the ground, off the gate', groundMin(f) ?? 0, true], ['In the air', f.air ?? 0, false]]} />,
    stretch: () => <Bars go={go} rows={[['The flight as sold', f.sched_elapsed ?? 0, false], ['From scheduled departure to arrival', journey, true]]} />,
    road: () => <Bars go={go} rows={[['By road', f.drive ?? 0, false], ['By air, in the event', journey, true]]} />,
    taxi: () => <>
      <motion.path {...grow} d="M20 215H300q50 0 50-45t-50-45H130q-45 0-45-42t45-42h210" fill="none" stroke="currentColor" strokeWidth="30" strokeOpacity=".22" />
      <motion.path {...grow} d="M20 215H300q50 0 50-45t-50-45H130q-45 0-45-42t45-42h210" fill="none" stroke="currentColor" strokeWidth="3" />
      <Plane x={352} y={24} s={1.2} /><T x={20} y={184} size={15}>Gate</T></>,
    overtake: () => { const n = Math.min(+params[0] || 1, 6); return <>
      {Array.from({ length: n }, (_, i) => <motion.g key={i} initial={false} animate={{ x: go ? 0 : -430 }} transition={{ duration: 1, delay: i * .18, ease: 'easeOut' }}><Plane x={390 - (i % 3) * 125} y={18 + Math.floor(i / 3) * 62 + (i % 3) * 8} s={1.1} /></motion.g>)}
      <path d="M0 232h480" stroke="currentColor" strokeWidth="5" /><path d="M20 232v-62h42v62" fill="none" stroke="currentColor" strokeWidth="5" /><Plane x={74} y={188} s={1.4} /><T x={190} y={218}>You</T></> },
    speed: () => { const at = (v: number) => 14 + (Math.min(v, 80) / 80) * 440, v = +params[0]; return <>
      <path d="M14 150h440" stroke="currentColor" strokeWidth="4" />
      {([[3, 'Walking'], [12, 'Bicycle'], [30, 'Town traffic'], [65, 'Highway']] as const).map(([s, l], i) => <g key={l}><path d={`M${at(s)} 150v${i % 2 ? 44 : 18}`} stroke="currentColor" strokeWidth="3" /><T x={at(s) + (i ? 0 : -24)} y={i % 2 ? 214 : 188} anchor={i ? 'middle' : 'start'} size={14}>{l}</T></g>)}
      <motion.g initial={false} animate={{ x: go ? at(v) - 40 : 0 }} transition={{ duration: 1.1, ease: 'easeOut' }}><path d="M40 118v32" stroke="currentColor" strokeWidth="7" /><Plane x={0} y={74} s={1.1} /></motion.g></> },
    films: () => { const n = Math.min(+params[0], 12), w = Math.min(470 / n, 150); return <>{Array.from({ length: n }, (_, i) => <motion.g key={i} initial={false} animate={{ opacity: go ? 1 : 0 }} transition={{ delay: i * .1 }} transform={`translate(${5 + i * w} 50)`}>
      <path fillRule="evenodd" fill="currentColor" d={`M0 0h${w - 5}v150H0zM8 24h${w - 21}v102H8z`} />{[0, 1, 2].map((k) => <path key={k} d={`M${8 + (k * (w - 21)) / 2.6} 9h${(w - 21) / 6}v7h-${(w - 21) / 6}zm0 125h${(w - 21) / 6}v7h-${(w - 21) / 6}z`} fill="var(--panel)" />)}
      <T x={(w - 5) / 2} y={88} anchor="middle" size={Math.min(38, w / 1.6)} sign>{i + 1}</T></motion.g>)}</> },
    calendar: () => <>{[0, 1].map((k) => { const d = weekday(date, Math.floor((k ? f.arr ?? 0 : f.sched_dep) / 1440)); return <g key={k} transform={`translate(${20 + k * 235} 30) rotate(${k ? 3 : -2} 100 100)`}>
      <path d="M0 0h200v190H0z" fill={k ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="6" /><path d="M45-14v28M155-14v28" stroke="currentColor" strokeWidth="10" />
      <text x="100" y="118" textAnchor="middle" fontFamily="Sign" fontWeight="800" fontSize="66" fill={k ? 'var(--panel)' : 'currentColor'}>{d.slice(0, 3).toUpperCase()}</text>
      <text x="100" y="156" textAnchor="middle" fontFamily="Archivo" fontWeight="600" fontSize="17" fill={k ? 'var(--panel)' : 'currentColor'}>{k ? 'Delivered' : 'Booked'}</text></g> })}</>,
    loop: () => <><motion.path {...grow} d="M240 210C40 210 40 40 240 40S440 210 240 210" fill="none" stroke="currentColor" strokeWidth="5" strokeDasharray="1 12" strokeLinecap="round" /><circle cx="240" cy="210" r="13" fill="currentColor" /><Plane x={196} y={22} s={1.3} flip /><T x={240} y={168} anchor="middle" size={52} sign>{f.o}</T></>,
    detour: () => { const v = f.div_airports[0] ?? ''; return <><path d="M50 190H430" stroke="currentColor" strokeWidth="3" /><motion.path {...grow} d="M50 190 270 50 430 190" fill="none" stroke="currentColor" strokeWidth="9" />
      {([[50, 190, f.o], [270, 50, v], [430, 190, f.d]] as const).map(([x, y, c], i) => <g key={i}><circle cx={x} cy={y} r="13" fill="currentColor" /><T x={i === 1 ? x + 26 : x} y={i === 1 ? y + 8 : y + 48} anchor={i === 1 ? 'start' : 'middle'} size={40} sign>{c}</T></g>)}</> },
    clock: () => { const early = f.dep_delay != null && f.dep_delay < 0 && (f.arr_delay ?? 0) >= 120; return early
      ? <><Clock x={110} m={f.sched_dep} label={`Due out ${clock(f.sched_dep)}`} /><Clock x={360} m={f.dep!} label={`Left ${clock(f.dep)}`} /></>
      : f.arr == null || f.sched_arr == null ? null : <><Clock x={110} m={f.sched_arr} label={`Due in ${clock(f.sched_arr)}`} /><Clock x={360} m={f.arr} label={`Arrived ${clock(f.arr)}`} /></> },
    chain: () => <>{[0, 1, 2].map((i) => <g key={i}><Plane x={10 + i * 160} y={110} s={1.5} />{i < 2 && <path d={`M${122 + i * 160} 130h44`} stroke="currentColor" strokeWidth="6" strokeDasharray="10 6" />}</g>)}<T x={62} y={190} anchor="middle">Late</T><T x={222} y={190} anchor="middle">Therefore late</T><T x={382} y={190} anchor="middle">You</T></>,
  }
  return <div ref={ref} aria-hidden><svg viewBox="0 0 480 260" className="block h-auto w-full overflow-visible">{draw[kind]?.()}</svg></div>
}

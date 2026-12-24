import { motion } from 'motion/react'
import { useMemo } from 'react'
import { useReducedMotion, useSeen } from '../hooks'
import type { Airports, Flight } from '../types'
import { getJSON, useLoad } from '../utils/data'

type Land = [lat: number, runs: [number, number][]][]
type Pt = [number, number]
const W = 640, H = 440

/** Real coordinates, real land, real legs. Paths are symbolic arcs, not radar tracks. */
export function RouteMap({ f, air, ink = '#151614', path = '#D94335', className = '' }: { f: Flight; air: Airports; ink?: string; path?: string; className?: string }) {
  const land = useLoad<Land>(() => getJSON('reference/land.json'), [])
  const states = useLoad<number[][]>(() => getJSON('reference/states.json'), [])
  const [ref, seen] = useSeen<HTMLDivElement>()
  const reduced = useReducedMotion()

  const m = useMemo(() => {
    const flown = !f.cancelled
    const stops = f.cancelled ? [f.o, f.d] : [f.o, ...f.div_airports, ...(f.div_airports.length && !f.div_reached ? [] : [f.d])]
    const all = [...new Set([...stops, f.d])]
    if (all.some((c) => !air[c])) return null
    const at = (c: string): Pt => [air[c][0], air[c][1] > 0 ? air[c][1] - 360 : air[c][1]]
    const lats = all.map((c) => at(c)[0]), lons = all.map((c) => at(c)[1])
    const midLat = (Math.min(...lats) + Math.max(...lats)) / 2, midLon = (Math.min(...lons) + Math.max(...lons)) / 2
    const k = Math.cos((midLat * Math.PI) / 180)
    const spanX = Math.max((Math.max(...lons) - Math.min(...lons)) * k * 1.5, 13), spanY = Math.max((Math.max(...lats) - Math.min(...lats)) * 1.7, 9)
    const s = Math.min(W / spanX, H / spanY)
    const xy = (lat: number, lon: number): Pt => [W / 2 + (lon - midLon) * k * s, H / 2 - (lat - midLat) * s]
    const arc = (a: Pt, b: Pt) => {
      const home = Math.hypot(b[0] - a[0], b[1] - a[1]) < 4
      if (home) return `M${a} c${s * 2.4},${-s * 3.6} ${-s * 2.4},${-s * 3.6} 0,0`
      const dx = b[0] - a[0], dy = b[1] - a[1]
      return `M${a} Q${[(a[0] + b[0]) / 2 + dy * .18 * Math.sign(dx || 1), (a[1] + b[1]) / 2 - Math.abs(dx) * .18]} ${b}`
    }
    const p = Object.fromEntries(all.map((c) => [c, xy(...at(c))]))
    const legs = stops.slice(1).map((c, i) => arc(p[stops[i]], p[c]))
    return { p, legs, xy, s, k, flown, all, planned: f.div_airports.length ? arc(p[f.o], p[f.d]) : null }
  }, [f, air])

  const dots = useMemo(() => {
    if (!m || land.state !== 'ready') return ''
    // Densify the one-degree land mask when zoomed in; thin it when zoomed out.
    const step = m.s > 34 ? .5 : m.s < 9 ? 2 : 1
    let d = ''
    for (const [lat, runs] of land.data) for (let a = 0; a < 1; a += Math.min(step, 1)) {
      if (step === 2 && lat % 2) continue
      for (const [x1, x2] of runs) for (let lon = step === 2 ? Math.ceil(x1 / 2) * 2 : x1; lon <= x2 + (step < 1 ? .5 : 0); lon += step) {
        const [x, y] = m.xy(lat + a, lon)
        if (x > 4 && x < W - 4 && y > 4 && y < H - 4) d += `M${x.toFixed(1)} ${y.toFixed(1)}h.01`
      }
    }
    return d
  }, [m, land])

  const borders = useMemo(() => {
    if (!m || states.state !== 'ready') return ''
    return states.data.map((l) => {
      let d = '', near = false
      for (let i = 0; i < l.length; i += 2) {
        const [x, y] = m.xy(l[i + 1], l[i])
        near ||= x > -W && x < 2 * W && y > -H && y < 2 * H
        d += `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`
      }
      return near ? d : ''
    }).join('')
  }, [m, states])

  if (!m) return null
  const go = seen || reduced
  return (
    <div ref={ref} className={className}>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`Route map: ${[f.o, ...f.div_airports, f.div_airports.length && !f.div_reached ? '' : f.d].filter(Boolean).join(' to ')}`} className="block w-full overflow-hidden">
        <path d={dots} stroke={ink} strokeOpacity=".3" strokeWidth="3.4" strokeLinecap="round" />
        <path d={borders} fill="none" stroke={ink} strokeOpacity=".32" strokeWidth="1.2" strokeLinejoin="round" />
        {m.planned && <path d={m.planned} fill="none" stroke={ink} strokeWidth="1.5" strokeOpacity=".7" />}
        {m.legs.map((d, i) => (
          <g key={i}>
            <mask id={`leg${i}`}><motion.path d={d} fill="none" stroke="#fff" strokeWidth="14" initial={false} animate={{ pathLength: go ? 1 : 0 }} transition={reduced ? { duration: 0 } : { duration: 1.1, delay: .2 + i * 1.1, ease: 'easeInOut' }} /></mask>
            <path d={d} fill="none" stroke={path} strokeWidth="5" strokeDasharray={m.flown ? '.1 10' : '.1 18'} strokeLinecap="round" mask={`url(#leg${i})`} opacity={m.flown ? 1 : .5} />
          </g>
        ))}
        {m.all.map((c) => {
          const [x, y] = m.p[c], left = x > W * .72
          return <g key={c}><circle cx={x} cy={y} r="7" fill={ink} /><circle cx={x} cy={y} r="2.5" fill={path} />
            <text x={x + (left ? -14 : 14)} y={y + 22} textAnchor={left ? 'end' : 'start'} fill={ink} fontFamily="Sign" fontWeight="800" fontSize="34">{c}</text></g>
        })}
      </svg>
      {m.planned && <p className="label mt-3 opacity-80">Solid line: as sold. Dotted line: as flown, simplified.</p>}
    </div>
  )
}

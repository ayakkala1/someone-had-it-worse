import { motion } from 'motion/react'
import { RouteMap } from '../illustrations/RouteMap'
import type { Airports, Flight, Report } from '../types'
import { clock, dayOffset, hm, weekday } from '../utils/format'
import { caption, context, EVENT } from '../utils/story'

const BAD = new Set(['back_gate', 'div_on', 'cancelled', 'stranded'])
const LOCAL_AT_DEST = new Set(['sched_arr', 'on', 'arr'])

interface Entry { key: string; time: string | null; day: string | null; title: string; text: string; bad?: boolean; gap: number | null; reported?: boolean }

function entries(f: Flight, date: string, air: Airports, reported?: Report['reported']): Entry[] {
  const ctx = context(f, date, air)
  const tz = f.sched_arr != null && f.sched_elapsed != null ? f.sched_arr - f.sched_dep - f.sched_elapsed : 0
  let last: number | null = null, day = -1
  const out: Entry[] = f.tl.map((r) => {
    const [kind, m] = r
    // Clocks at a diversion stop have no date or timezone on record, so no gap is claimed.
    const bare = kind.startsWith('div_')
    const abs: number | null = m == null || bare ? null : m - (LOCAL_AT_DEST.has(kind) ? tz : 0)
    const gap: number | null = abs != null && last != null ? abs - last : null
    last = bare ? null : abs ?? last
    let d = m == null || bare ? day : dayOffset(m)
    // An overnight stop shows as a clock that went backwards by more than a timezone could explain.
    if (kind === 'div_off' && m != null && f.div_on != null && m < f.div_on - 180 && f.wheels_on != null && dayOffset(f.wheels_on) === day + 1) d = day + 1
    const label = d !== day ? weekday(date, d) : null
    day = d
    return { key: kind, time: clock(m), day: label, title: EVENT[kind], text: caption(r, ctx), bad: BAD.has(kind), gap }
  })
  for (const [t, title, text] of reported ?? []) {
    const at = out.findIndex((e) => (e.time && e.time > t) || e.key === 'first_dep')
    const i = at < 0 ? out.length : at, mins = (c?: string | null) => (c ? +c.slice(0, 2) * 60 + +c.slice(3) : null)
    const now = mins(t)!, before = mins(out[i - 1]?.time), after = mins(out[i]?.time)
    if (out[i]) out[i].gap = after == null ? null : after - now
    out.splice(i, 0, { key: t, time: t, day: null, title, text, gap: before == null ? null : now - before, reported: true })
  }
  return out
}

/** Waiting is drawn to scale, compressed: the longer the gap, the longer the scroll. */
const space = (gap: number | null) => (gap == null || gap < 20 ? 28 : Math.min(28 + Math.sqrt(gap) * 6.5, 240))

export function Timeline({ f, date, air, reported, demo, title = 'A series of unfortunate events' }: { f: Flight; date: string; air: Airports; reported?: Report['reported']; demo?: boolean; title?: string }) {
  if (!f.tl.length) return null
  return (
    <section className="paper on-paper py-20 sm:py-28">
      <div className="wrap grid gap-12 lg:grid-cols-[1fr_1.05fr] lg:gap-20">
        <div className="self-start lg:sticky lg:top-10">
          <h2 className="section-title">{title}</h2>
          <RouteMap f={f} air={air} className="mt-8" />
          <p className="mt-6 max-w-[48ch] text-[.9375rem] text-faded">{demo ? 'Demonstration data, not an official record. The schedule, boarding and gate departures come from Alaska’s flight status page. The other times come from aircraft tracks by adsb.lol, and gate arrivals are approximate.' : 'Times are local to each airport and come from the flight’s own record. Boarding, announcements and reasons are not recorded, so they are not here.'}</p>
        </div>
        <ol className="relative">
          {entries(f, date, air, reported).map((e, i) => (
            <motion.li key={e.key} style={{ paddingTop: i ? space(e.gap) : 0 }} className="group relative grid grid-cols-[6.5rem_1fr] gap-x-5 sm:grid-cols-[9.5rem_1fr] sm:gap-x-8"
              initial={{ opacity: .001, x: 24 }} whileInView={{ opacity: 1, x: 0 }} viewport={{ once: true, margin: '0px 0px -12% 0px' }} transition={{ duration: .45, ease: [.2, .8, .2, 1] }}>
              {i > 0 && <span aria-hidden className="absolute left-[6.5rem] top-1 ml-2.5 w-0 -translate-x-1/2 border-l-[3px] border-dotted border-terminal sm:left-[9.5rem] sm:ml-4" style={{ height: space(e.gap) - 8 }} />}
              {e.gap != null && e.gap >= 45 && <span className="label absolute left-0 w-[6.5rem] text-right text-faded sm:w-[9.5rem]" style={{ top: space(e.gap) / 2 - 8 }}>{hm(e.gap)}</span>}
              <div className="text-right">
                {e.day && <p className="label mb-1 text-cancelled">{e.day}</p>}
                {e.time ? <time className={`sign text-[2.75rem] tabular-nums sm:text-[4rem] ${e.bad ? 'text-cancelled' : ''}`}>{e.time}</time> : <span className="label text-faded">Time not recorded</span>}
              </div>
              <div className={`pb-1 ${e.day ? 'pt-[1.35rem]' : 'pt-1'}`}>
                <h3 className="font-sans text-base font-bold leading-snug tracking-normal sm:text-lg">{e.title}{e.reported && <span className="label ml-2 text-cancelled">Airline’s status page</span>}</h3>
                <p className="text-base leading-snug sm:text-lg">{e.text}</p>
              </div>
            </motion.li>
          ))}
        </ol>
      </div>
    </section>
  )
}

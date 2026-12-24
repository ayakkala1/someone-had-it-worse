import T from '../../../pipeline/storytelling/templates.json'
import type { Airports, Flight, PerspectiveRow, TimelineRow } from '../types'
import { cityOnly, dayOffset, weekday } from './format'

export type Ctx = Record<string, string>

export function context(f: Flight, date: string, air: Airports): Ctx {
  const city = (c?: string) => (c ? cityOnly(air[c]?.[3]) || c : '')
  return {
    origin: city(f.o), dest: city(f.d), div: city(f.div_airports[0]),
    depday: weekday(date, dayOffset(f.sched_dep)), arrday: weekday(date, dayOffset(f.arr ?? f.sched_arr ?? f.sched_dep)),
  }
}

const fill = (s: string, params: (string | number)[], ctx: Ctx) =>
  s.replace(/\{(\w+)\}/g, (_, k) => (/^\d+$/.test(k) ? String(params[+k] ?? '') : ctx[k] ?? ''))

export const caption = (r: TimelineRow, ctx: Ctx) => {
  const [, , pool, i, ...p] = r
  return fill((T.timeline as Record<string, string[]>)[pool][i], p, ctx)
}
export const deckLine = (d: [string, number] | null, ctx: Ctx) =>
  d ? fill((T.deck as Record<string, string[]>)[d[0]][d[1]], [], ctx) : ''

export function insight(r: PerspectiveRow, ctx: Ctx) {
  const [key, i, ...p] = r
  const t = (T.perspective as Record<string, { art: string; fig: string; text: string[] }>)[key]
  return { key, art: t.art, figure: fill(t.fig, p, ctx), text: fill(t.text[i], p, ctx), params: p }
}

export const EVENT: Record<string, string> = {
  sched_dep: 'Scheduled departure', first_dep: 'Left the gate', back_gate: 'Returned to gate', dep: 'Gate departure',
  off: 'Takeoff', div_on: 'Landed elsewhere', div_off: 'Took off again', sched_arr: 'Scheduled arrival',
  on: 'Landing', arr: 'Gate arrival', cancelled: 'Cancelled', stranded: 'End of record',
}

import { useEffect, useState } from 'react'
import type { Airports, Flight, Meta, Report } from '../types'

const BASE = import.meta.env.BASE_URL
const cache = new Map<string, Promise<unknown>>()

export class NotFound extends Error {}

export function getJSON<T>(path: string): Promise<T> {
  if (!cache.has(path)) {
    const p = fetch(`${BASE}data/${path}`).then(async (r) => {
      // GitHub Pages answers a missing file with an HTML page.
      if (r.status === 404) throw new NotFound(path)
      if (!r.ok) throw new Error(`${r.status} for ${path}`)
      return r.json()
    })
    p.catch(() => cache.delete(path))
    cache.set(path, p)
  }
  return cache.get(path) as Promise<T>
}

export const getMeta = () => getJSON<Meta>('indexes/meta.json')
export const getAirports = () => getJSON<Airports>('reference/airports.json')
export const getReport = (date: string) =>
  getJSON<Report>(date === 'demo' ? 'reports/demo.json' : date === 'current' ? 'live/current.json' : `reports/${date.replaceAll('-', '/')}.json`)

type Shard = Record<string, unknown[]>
const decode = (row: unknown[], fields: Meta['fields']) =>
  Object.fromEntries(fields.map((f, i) => [f, row[i]])) as unknown as Flight

async function shard(date: string, airline: string, num: number) {
  const meta = await getMeta()
  if (!meta.lookup.includes(date)) throw new NotFound(`lookup ${date}`)
  const s = await getJSON<Shard>(`lookup/${date}/${airline}-${num % meta.shards}.json`)
  return { s, meta }
}

/** Every leg flown under a flight number that day; one number often covers several. */
export async function findFlights(date: string, airline: string, num: number): Promise<[string, Flight][]> {
  const { s, meta } = await shard(date, airline, num)
  return Object.entries(s).filter(([id]) => id.startsWith(`${airline}${num}-`)).map(([id, r]) => [id, decode(r, meta.fields)])
}

export async function getFlight(date: string, id: string): Promise<{ flight: Flight; report: Report }> {
  const report = await getReport(date)
  if (report.flights[id]) return { flight: report.flights[id], report }
  const m = /^([A-Z0-9]{2})(\d+)-/.exec(id)
  if (!m) throw new NotFound(id)
  const { s, meta } = await shard(date, m[1], +m[2])
  if (!s[id]) throw new NotFound(id)
  return { flight: decode(s[id], meta.fields), report }
}

export type Load<T> = { state: 'loading' } | { state: 'ready'; data: T } | { state: 'missing' } | { state: 'error' }

export function useLoad<T>(load: () => Promise<T>, deps: unknown[]): Load<T> {
  const [v, set] = useState<Load<T>>({ state: 'loading' })
  useEffect(() => {
    let on = true
    set({ state: 'loading' })
    load().then((data) => on && set({ state: 'ready', data }), (e) => on && set({ state: e instanceof NotFound ? 'missing' : 'error' }))
    return () => { on = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  return v
}

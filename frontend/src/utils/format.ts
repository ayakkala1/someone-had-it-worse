import type { Flight, Meta, Num, Status } from '../types'

export const AIRLINES: Record<string, string> = {
  AA: 'American Airlines', AS: 'Alaska Airlines', B6: 'JetBlue Airways', DL: 'Delta Air Lines', F9: 'Frontier Airlines',
  G4: 'Allegiant Air', HA: 'Hawaiian Airlines', NK: 'Spirit Airlines', UA: 'United Airlines', WN: 'Southwest Airlines',
  ZZ: 'Imaginary Air', OO: 'SkyWest', YX: 'Republic', MQ: 'Envoy Air', '9E': 'Endeavor Air', OH: 'PSA Airlines',
  PT: 'Piedmont', QX: 'Horizon Air', G7: 'GoJet', C5: 'CommuteAir', YV: 'Mesa', ZW: 'Air Wisconsin',
}
export const airline = (c: string) => AIRLINES[c] ?? c

const p2 = (n: number) => String(n).padStart(2, '0')
export const clock = (m: Num) => (m == null ? null : `${p2(Math.floor((((m % 1440) + 1440) % 1440) / 60))}:${p2(((m % 60) + 60) % 60)}`)
export const dayOffset = (m: number) => Math.floor(m / 1440)

/** "18h 09m". Compact, for boards and passes. */
export const hm = (m: number) => {
  const a = Math.abs(Math.round(m)), h = Math.floor(a / 60)
  return h ? `${h}h ${p2(a % 60)}m` : `${a}m`
}

const utc = (d: string) => new Date(`${d}T00:00:00Z`)
const fmt = (d: Date, o: Intl.DateTimeFormatOptions) => d.toLocaleDateString('en-US', { timeZone: 'UTC', ...o })
export const addDays = (d: string, n: number) => { const x = utc(d); x.setUTCDate(x.getUTCDate() + n); return x.toISOString().slice(0, 10) }
/** The same day of another month, or that month's last day if it is shorter. */
export const addMonths = (d: string, n: number) => { const x = utc(`${d.slice(0, 7)}-01`); x.setUTCMonth(x.getUTCMonth() + n + 1, 0); x.setUTCDate(Math.min(+d.slice(8), x.getUTCDate())); return x.toISOString().slice(0, 10) }
export const longDate = (d: string) => fmt(utc(d), { month: 'long', day: 'numeric', year: 'numeric' })
export const fullDate = (d: string) => fmt(utc(d), { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })
export const monthDay = (d: string) => fmt(utc(d), { month: 'long', day: 'numeric' })
export const monthYear = (d: string) => fmt(utc(d), { month: 'long', year: 'numeric' })
export const passDate = (d: string) => `${d.slice(8)} ${fmt(utc(d), { month: 'short' })} ${d.slice(0, 4)}`.toUpperCase()
export const weekday = (d: string, plus = 0) => fmt(utc(addDays(d, plus)), { weekday: 'long' })
/** Whether a day has only estimates: the official records have not reached it, but aircraft tracks have. */
export const unofficial = (d: string, m: Pick<Meta, 'latest' | 'suspects'>) => /^\d{4}-\d\d-\d\d$/.test(d) && d > m.latest && !!m.suspects && d <= m.suspects
/** The newest day with a page: an estimate while the official records are behind. */
export const newest = (m: Pick<Meta, 'latest' | 'suspects'>) => (m.suspects && m.suspects > m.latest ? m.suspects : m.latest)
export const localToday = () => { const n = new Date(); return `${n.getFullYear()}-${p2(n.getMonth() + 1)}-${p2(n.getDate())}` }

export const issueNo = (n: number) => String(n).padStart(3, '0')
export const code = (f: Pick<Flight, 'al' | 'fl'>) => `${f.al} ${f.fl}`
export const splitId = (id: string) => { const m = /^([A-Z0-9]{2})(\d+)/.exec(id)!; return `${m[1]} ${m[2]}` }
export const index1 = (m: number) => m.toFixed(1)
/** Never rounds up to a claim the data does not support. */
export const pctText = (p: number) => { const d = p >= 99 ? 2 : p >= 10 ? 0 : 1; return `${(Math.floor(p * 10 ** d + 1e-6) / 10 ** d).toFixed(d)}%` }

export function status(f: Flight): Status {
  if (f.cancelled) return 'CANCELLED'
  if (f.div_airports.length) return f.div_reached ? 'DIVERTED' : 'STRANDED'
  const l = f.arr_delay ?? 0
  return l > 15 ? 'DELAYED' : l <= -15 ? 'EARLY' : 'ON TIME'
}
export const STATUS_COLOR: Record<Status, string> = {
  CANCELLED: 'var(--color-cancelled)', STRANDED: 'var(--color-cancelled)', DIVERTED: 'var(--color-delayed)',
  DELAYED: 'var(--color-delayed)', EARLY: 'var(--color-ontime)', 'ON TIME': 'var(--color-ontime)',
}
/** Away from the gate without flying: gate-return stints plus the final taxi-out. */
export const groundMin = (f: Flight) => (f.taxi_out == null && f.gate_return_min == null ? null : (f.taxi_out ?? 0) + (f.gate_return_min ?? 0))
export const delayText = (f: Flight) =>
  f.cancelled ? 'CANCELLED' : f.arr_delay == null ? 'DID NOT ARRIVE' : f.arr_delay > 0 ? `${hm(f.arr_delay).toUpperCase()} LATE` : f.arr_delay < 0 ? `${hm(f.arr_delay).toUpperCase()} EARLY` : 'ON TIME'
export const cityOnly = (s?: string) => (s ?? '').split(',')[0].split('/')[0]

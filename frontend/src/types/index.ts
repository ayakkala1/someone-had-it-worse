/** Mirrors pipeline/reporting/build.py. Clocks are minutes since local midnight of the flight date. */
export type Num = number | null
export type TimelineRow = [kind: string, minute: Num, pool: string, variant: number, ...params: string[]]
export type PerspectiveRow = [key: string, variant: number, ...params: string[]]

export interface Flight {
  al: string; fl: number; op: string; o: string; d: string
  sched_dep: number; dep: Num; wheels_off: Num; wheels_on: Num; arr: Num; sched_arr: Num
  first_dep: Num; dep_delay: Num; arr_delay: Num; taxi_out: Num; taxi_in: Num; air: Num
  sched_elapsed: Num; distance: Num; gate_return_min: Num; gate_return_longest: Num
  div_airports: string[]; div_reached: boolean; div_on: Num; div_off: Num
  cancelled: boolean; cancel_code: string; causes: number[] | null
  misery: number; rank: Num; worse: Num; pct: Num; hist: Num; parts: [string, number][]
  beaten: number; drive: Num
  tl: TimelineRow[]; px: PerspectiveRow[]; deck: [string, number] | null
}

export type Kind = 'historical' | 'completed' | 'live' | 'demonstration'
export type Status = 'CANCELLED' | 'DIVERTED' | 'STRANDED' | 'DELAYED' | 'EARLY' | 'ON TIME'
export type HallRow = [id: string, date: string, o: string, d: string, delay: Num, status: Status, misery: number]

export interface Report {
  date: string; kind: Kind; issue?: number; winner: string
  coverage: { source: string; source_url: string; population: string; unobserved: string[] }
  baseline: { flights: number; months: string[] }
  stats: { analyzed: number; ranked: number; airlines: number; airports: number; cancelled: number; diverted: number; gate_returns: number; on_time_pct: number; median_misery: number }
  hall: HallRow[]
  awards: [key: string, id: string, metric: string][]
  flights: Record<string, Flight>
  /** Events from the airline's status page. Only ever present on demonstration reports. */
  reported?: [clock: string, title: string, caption: string][]
}

/** Mirrors pipeline/diversions.py. `al` is the airline that flew it, which may not be the one on the ticket. */
export interface Diversion { al: string; fl: number; o: string; to: string; at: string; off: number; landed: number; onward_off: Num; onward_on: Num }
export interface Diversions { date: string; source: string; source_url: string; seen: number; checked: number; flights: Diversion[] }
/** Mirrors pipeline/suspects.py. Clocks are minutes since local midnight of the flight's day. `al` is the ticket, `op` who flew it. */
export interface Suspect { al: string; fl: number; op: string; o: string; d: string; late: number; usual_off: number; usual_on: number; off: number; on: number; at: string | null; first_off: Num }
export interface Suspects { source: string; source_url: string; days: Record<string, { compared: number; flights: Suspect[] }> }
export type DateRow = [date: string, issue: number, id: string, delay: Num, status: Status, misery: number, analyzed: number, deck: [string, number]]
export interface Meta { current: string | null; suspects?: string | null; first: string; latest: string; lookup: string[]; shards: number; fields: (keyof Flight)[]; scoring: Scoring }
export interface Scoring {
  version: string
  delay: { weight: number; absolute_share: number; absolute_scale_min: number; relative_scale: number; grace_min: number }
  ground: { weight: number }; gate_return: { weight: number }; diversion: { weight: number }; overnight: { weight: number }; revisions: { weight: number }
  cancelled: { base: number }; stranded: { base: number }
}
export type Airports = Record<string, [lat: number, lon: number, name: string, city: string]>
export interface Conditions { observed: string; fetched: string; rows: { airport: string; type: string; reason: string; detail: string }[] }

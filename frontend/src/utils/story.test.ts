import { readFileSync, readdirSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import type { Airports, Report } from '../types'
import { clock, hm, pctText } from './format'
import { caption, context, deckLine, insight } from './story'

const data = resolve(import.meta.dirname, '../../../data')
const read = (p: string) => JSON.parse(readFileSync(resolve(data, p), 'utf8'))
const air: Airports = read('reference/airports.json')
const months = readdirSync(resolve(data, 'reports/2026'))
const reports: Report[] = [read('reports/demo.json'), ...months.flatMap((m) => readdirSync(resolve(data, 'reports/2026', m)).map((d) => read(`reports/2026/${m}/${d}`)))]

describe('format', () => {
  it('wraps clocks past midnight', () => { expect(clock(1560)).toBe('02:00'); expect(clock(-20)).toBe('23:40') })
  it('formats durations', () => { expect(hm(317)).toBe('5h 17m'); expect(hm(9)).toBe('9m') })
  it('never rounds a percentile up', () => { expect(pctText(99.9999)).toBe('99.99%'); expect(pctText(100)).toBe('100.00%') })
})

describe('every published report', () => {
  it('renders each sentence completely and in order', () => {
    for (const r of reports) for (const f of Object.values(r.flights)) {
      const ctx = context(f, r.date, air)
      const lines = [deckLine(f.deck, ctx), ...f.tl.map((x) => caption(x, ctx)), ...f.px.flatMap((x) => { const i = insight(x, ctx); return [i.text, i.figure] })]
      for (const l of lines) { expect(l.length, JSON.stringify(f)).toBeGreaterThan(0); expect(l).not.toMatch(/[{}]|undefined|null|NaN|\b1 (minutes|hours|films)\b/) }
    }
  })
  it('has a winner at the top, contributions that sum, and airports on the map', () => {
    for (const r of reports) {
      expect(r.hall[0][0]).toBe(r.winner)
      for (const f of Object.values(r.flights)) {
        expect(f.parts.reduce((a, [, p]) => a + p, 0)).toBeCloseTo(f.misery, 0)
        for (const c of [f.o, f.d, ...f.div_airports]) expect(air[c], c).toBeDefined()
      }
    }
  })
  it('issues each number once and keeps No. 1 for AS11', () => {
    const n = reports.slice(1).map((r) => r.issue)
    expect(new Set(n).size).toBe(n.length); expect(n).not.toContain(1)
  })
})

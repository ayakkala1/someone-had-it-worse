import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it, vi } from 'vitest'
import type { Site } from '../App'
import type { Flight, Report } from '../types'
import { useLoad } from '../utils/data'
import { FlightPage } from './FlightPage'

vi.mock('../utils/data', async (load) => ({ ...(await load<typeof import('../utils/data')>()), useLoad: vi.fn() }))
// The real hook asks the browser, and there is none here.
vi.mock('../hooks', async (load) => ({ ...(await load<typeof import('../hooks')>()), useReducedMotion: () => true }))
vi.mock('../illustrations/RouteMap', () => ({ RouteMap: () => null }))

const read = (p: string) => JSON.parse(readFileSync(resolve(import.meta.dirname, '../../../data', p), 'utf8'))
const report: Report = read('reports/2026/10/05.json')
const id = report.winner, site = { air: read('reference/airports.json') } as Site

function page(flight: Flight) {
  vi.mocked(useLoad).mockReturnValue({ state: 'ready', data: { flight, report } })
  return renderToStaticMarkup(<FlightPage date={report.date} id={id} site={site} />)
}

it('scores a ranked flight and offers to share it', () => {
  expect(page(report.flights[id])).toMatch(/Misery index.*Share my suffering/s)
})

it('shows an excluded flight a plain notice, with no score, joke or share button', () => {
  // What the lookup holds for a flight in data/reference/exclusions.json.
  const html = page({ ...report.flights[id], rank: null, worse: null, pct: null, hist: null, tl: [], px: [], deck: null })
  expect(html).toContain('This flight is on file but not ranked.')
  expect(html).not.toMatch(/misery|share|suffering|worse/i)
})

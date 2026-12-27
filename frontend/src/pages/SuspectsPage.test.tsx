import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it, vi } from 'vitest'
import type { Site } from '../App'
import { Masthead } from '../components/Masthead'
import type { DateRow, Meta, Suspect } from '../types'
import { useLoad, type Load } from '../utils/data'
import { newest } from '../utils/format'
import { SuspectDay, SuspectsPage } from './SuspectsPage'

vi.mock('../utils/data', async (load) => ({ ...(await load<typeof import('../utils/data')>()), useLoad: vi.fn() }))
vi.mock('../utils/router', async (load) => ({ ...(await load<typeof import('../utils/router')>()), usePath: () => '/' }))
vi.mock('../hooks', async (load) => ({ ...(await load<typeof import('../hooks')>()), useReducedMotion: () => true }))

const air = { SEA: [47, -122, '', 'Seattle, WA'], SJC: [37, -122, '', 'San Jose, CA'], PDX: [45, -122, '', 'Portland, OR'] }
function page(v: Load<unknown>, latest = '2026-10-31') {
  vi.mocked(useLoad).mockReturnValue(v)
  return renderToStaticMarkup(<SuspectsPage site={{ air, meta: { latest } } as unknown as Site} />)
}
const f: Suspect = { al: 'AS', fl: 11, op: 'QX', o: 'SEA', d: 'SJC', late: 299, usual_off: 1125, usual_on: 1238, off: 1424, on: 1537, at: null, first_off: null }
const list = (days: Record<string, Suspect[]>, latest?: string) =>
  page({ state: 'ready', data: { source: 'adsb.lol', source_url: 'https://www.adsb.lol/', days: Object.fromEntries(Object.entries(days).map(([d, flights]) => [d, { compared: 9, flights }])) } }, latest)
const text = (html: string) => html.replace(/<[^>]+>/g, '')

it('compares a flight with its usual time, and rounds what it cannot know exactly', () => {
  const t = text(list({ '2026-12-21': [f] }))
  expect(t).toMatch(/AS 11Alaska Airlines, flown by Horizon Air.*About 5h 00m later than usual.*Usually lands around 20:40\. Landed at 01:37 \+1 day\./)
})

it('says where a flight went first', () => {
  expect(text(list({ '2026-12-21': [{ ...f, at: 'PDX' }] }))).toContain('Took off at 23:44 and landed in Portland first.')
  expect(text(list({ '2026-12-21': [{ ...f, at: 'SEA', first_off: 1130 }] }))).toContain('Took off at 18:50 and came back. Another departure left at 23:44.')
})

it('drops days that have an official report', () => {
  const days = { '2026-11-30': [f], '2026-12-01': [{ ...f, fl: 12 }] }
  expect(text(list(days))).toContain('November 2026')
  expect(text(list(days, '2026-11-30'))).not.toContain('November 2026')
  expect(list(days, '2026-12-31')).toContain('No suspects at large.')
  expect(page({ state: 'missing' })).toContain('No suspects at large.')
})

it('says when a day has a gap', () => {
  const t = text(list({ '2026-12-20': [], '2026-12-21': [f] }))
  expect(t).toMatch(/December 20, 2026The tracks have a gap of several hours on this day, so we list nobody\./)
  expect(t.match(/gap of several hours/g)).toHaveLength(1)
})

it('names no winner and gives no score or share button', () => {
  const t = list({ '2026-12-21': [f] })
  expect(t).not.toMatch(/misery|winner|suffering|share|No\. \d/i)
  expect(t).toContain('often not among them')
})

const meta = { latest: '2026-10-31', suspects: '2026-12-25' } as Meta
function day(flights: Suspect[]) {
  vi.mocked(useLoad).mockReturnValue({ state: 'ready', data: { days: { '2026-11-01': { compared: 9, flights } } } })
  return renderToStaticMarkup(<SuspectDay date="2026-11-01" site={{ air, meta } as unknown as Site} />)
}

it('gives an unrecorded day its own page, with the caveat', () => {
  const t = text(day([f]))
  expect(t).toContain('November 1’s unofficial suspects')
  expect(t).toContain('Official flight records stop at October 31, 2026, so this day has no winner yet. These are our best guesses')
  expect(t).toContain('AS 11')
  expect(text(day([]))).not.toContain('best guesses')
  expect(text(day([]))).toContain('gap of several hours')
})

it('opens the site on the newest day, official or not', () => {
  expect(newest(meta)).toBe('2026-12-25')
  expect(newest({ ...meta, suspects: null })).toBe('2026-10-31')
  expect(newest({ ...meta, latest: '2026-12-31' })).toBe('2026-12-31')
  vi.mocked(useLoad).mockReturnValue({ state: 'ready', data: { days: { '2026-12-25': { compared: 9, flights: [f] } }, rows: [] } })
  const home = (isHome: boolean) => renderToStaticMarkup(<SuspectDay date="2026-12-25" isHome={isHome} site={{ air, meta } as unknown as Site} />)
  expect(home(true)).toContain('/report/2026-10-31')
  expect(home(false)).not.toContain('/report/2026-10-31')
})

it('lets the arrows go past the official records, as far as there are estimates', () => {
  const links = (date: string, m = meta) => [...renderToStaticMarkup(<Masthead date={date} dates={[['2026-10-30'], ['2026-10-31']] as unknown as DateRow[]} meta={m} />).matchAll(/\/report\/([\d-]+)/g)].map((x) => x[1])
  expect(links('2026-10-31')).toEqual(['2026-10-30', '2026-11-01'])
  expect(links('2026-11-01')).toEqual(['2026-10-31', '2026-11-02'])
  expect(links('2026-12-25')).toEqual(['2026-12-24'])
  expect(links('2026-10-31', { ...meta, suspects: null })).toEqual(['2026-10-30'])
})

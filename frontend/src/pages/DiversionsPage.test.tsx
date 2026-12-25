import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it, vi } from 'vitest'
import type { Site } from '../App'
import type { Diversion } from '../types'
import { useLoad, type Load } from '../utils/data'
import { DiversionsPage } from './DiversionsPage'

vi.mock('../utils/data', async (load) => ({ ...(await load<typeof import('../utils/data')>()), useLoad: vi.fn() }))
vi.mock('../hooks', async (load) => ({ ...(await load<typeof import('../hooks')>()), useReducedMotion: () => true }))

const air = { SEA: [47, -122, '', 'Seattle, WA'], SJC: [37, -122, '', 'San Jose, CA'], OAK: [37, -122, '', 'Oakland, CA'] }
function page(v: Load<unknown>) {
  vi.mocked(useLoad).mockReturnValue(v)
  return renderToStaticMarkup(<DiversionsPage site={{ air } as unknown as Site} />)
}
const list = (...flights: Diversion[]) => page({ state: 'ready', data: { date: '2026-12-21', source: 'adsb.lol', source_url: 'https://www.adsb.lol/', seen: 9, checked: 9, flights } })
const f: Diversion = { al: 'AS', fl: 11, o: 'SEA', to: 'SJC', at: 'OAK', off: 1380, landed: 1470, onward_off: 1530, onward_on: 1550 }
const text = (html: string) => html.replace(/<[^>]+>/g, '')

it('states where a flight was headed, where it landed and what followed', () => {
  const t = text(list(f))
  expect(t).toMatch(/AS 11.*Headed toSJC San Jose.*Landed atOAK Oakland.*Landed00:30 \+1 day.*Left for San Jose at 01:30 \+1 day, landed 01:50/)
})

it('says only that the aircraft flew again when the flight came back', () => {
  expect(text(list({ ...f, at: 'SEA', onward_off: null, onward_on: null }))).toContain('The aircraft has flown again since')
})

it('has no score, share button or invented list', () => {
  expect(list(f)).not.toMatch(/misery|suffering|<button/i)
  expect(list()).toContain('We found no diverted flights that day.')
  expect(page({ state: 'missing' })).toContain('No recent diversions to show.')
})

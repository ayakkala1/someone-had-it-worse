import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it } from 'vitest'
import { addMonths } from '../utils/format'
import { Calendar } from './DatePicker'

const range = { min: '2026-01-01', max: '2026-12-25', latest: '2026-10-31', has: (d: string) => d >= '2026-01-01' && d <= '2026-12-25' }
const draw = (at: string) => renderToStaticMarkup(<Calendar at={at} date="2026-11-06" range={range} move={() => {}} onPick={() => {}} />)
const links = (html: string) => [...html.matchAll(/\/report\/([\d-]+)/g)].map((x) => x[1])

it('links every day of the month that has a page, and no others', () => {
  expect(links(draw('2026-11-06'))).toHaveLength(30)
  expect(links(draw('2026-12-06')).at(-1)).toBe('2026-12-25')
  expect(draw('2026-12-06')).toMatch(/>31<\/span>/)
})

it('starts the month on the right weekday and marks the day being read', () => {
  expect(draw('2026-12-06')).toMatch(/<a style="grid-column-start:3"[^>]*data-day="2026-12-01"|data-day="2026-12-01"[^>]*grid-column-start:3/)
  expect(draw('2026-11-20')).toMatch(/aria-label="Friday, November 6, 2026, unofficial" aria-current="date"/)
  expect(draw('2026-12-06')).not.toContain('aria-current')
})

it('checks off the days with official records, and only those', () => {
  const checks = (html: string) => html.match(/<svg[^>]*absolute/g)?.length ?? 0
  expect(checks(draw('2026-10-06'))).toBe(31)
  expect(draw('2026-10-06')).toContain('October 31, 2026, official')
  expect(checks(draw('2026-11-06'))).toBe(0)
})

it('does not turn past the first or last month', () => {
  const off = (html: string) => [...html.matchAll(/<button[^>]*>/g)].map((b) => b[0].includes('disabled=""'))
  expect(off(draw('2026-01-10'))).toEqual([true, false])
  expect(off(draw('2026-06-10'))).toEqual([false, false])
  expect(off(draw('2026-12-10'))).toEqual([false, true])
})

it('keeps the day when the month changes, unless the month is too short', () => {
  expect(addMonths('2026-11-06', -1)).toBe('2026-10-06')
  expect(addMonths('2026-01-31', 1)).toBe('2026-02-28')
  expect(addMonths('2026-12-31', 1)).toBe('2027-01-31')
})

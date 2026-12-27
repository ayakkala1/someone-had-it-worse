// GitHub Pages serves files, not routes. Give each report a real page with its own
// link preview, and let 404.html run the app for everything else.
import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'

const dist = resolve(import.meta.dirname, '../dist')
const html = readFileSync(resolve(dist, 'index.html'), 'utf8')
const air = JSON.parse(readFileSync(resolve(dist, 'data/reference/airports.json'), 'utf8'))
const dates = JSON.parse(readFileSync(resolve(dist, 'data/indexes/dates.json'), 'utf8'))
const meta = JSON.parse(readFileSync(resolve(dist, 'data/indexes/meta.json'), 'utf8'))
const { days: suspects } = JSON.parse(readFileSync(resolve(dist, 'data/indexes/suspects.json'), 'utf8'))
const site = (process.env.SITE_URL ?? '').replace(/\/$/, '')
const esc = (s) => s.replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;')
const base = site ? html.replace(/(property="og:image" content=")[^"]*"/, `$1${site}/og.png"`) : html

function page(path, title, desc) {
  const out = base
    .replace(/<title>.*?<\/title>/, `<title>${esc(title)}</title>`)
    .replace(/(property="og:title" content=")[^"]*"/, (_, a) => `${a}${esc(title)}"`)
    .replace(/((?:name="description"|property="og:description") content=")[^"]*"/g, (_, a) => `${a}${esc(desc)}"`)
  mkdirSync(resolve(dist, path), { recursive: true })
  writeFileSync(resolve(dist, path, 'index.html'), out)
}
const city = (c) => (air[c]?.[3] ?? c).split(',')[0].split('/')[0]
const long = (date) => new Date(`${date}T00:00:00Z`).toLocaleDateString('en-US', { timeZone: 'UTC', month: 'long', day: 'numeric', year: 'numeric' })
for (const [date, no, id, delay, , misery] of dates) {
  const [, al, num, o, d] = /^(..)(\d+)-(\w+)-(\w+)/.exec(id)
  const day = long(date)
  const late = delay == null ? '' : ` ${Math.floor(delay / 60)}h ${String(delay % 60).padStart(2, '0')}m late.`
  page(`report/${date}`, `${al} ${num}, ${city(o)} to ${city(d)}: Misery Index ${misery.toFixed(1)}`, `The unluckiest flight in America on ${day}.${late} Issue No. ${String(no).padStart(3, '0')}. Thank you for your patience.`)
}
// Days with only estimates, until their month is official.
const guessed = Object.keys(suspects).filter((d) => d > meta.latest)
for (const date of guessed) page(`report/${date}`, `Unofficial suspects, ${long(date)}`, 'Official flight records have not reached this day. These are estimates from public aircraft tracks.')
page('report/demo', 'AS 11, Seattle to San Jose: the flight that started it', 'Five and a half hours late, and somebody still had it worse. Rebuilt from the airline’s status page and aircraft tracks.')
page('archive', 'A museum of extraordinarily unfortunate flights', `${dates.length} numbered boarding passes, permanently on display.`)
page('how-it-works', 'For your dissatisfaction: how the Misery Index works', 'Please study this card carefully before complaining.')
page('diversions', 'Recently diverted flights', 'US airline flights that landed somewhere other than planned, from public aircraft tracks.')
page('suspects', 'Unofficial suspects', 'The flights that seem to have had the worst of each day since the official records stop. Estimates, from public aircraft tracks.')
page('find', 'How unlucky were you?', 'Enter a flight number and a date. Find out how many flights had it worse.')
writeFileSync(resolve(dist, 'index.html'), base)
copyFileSync(resolve(dist, 'index.html'), resolve(dist, '404.html'))
writeFileSync(resolve(dist, '.nojekyll'), '')
console.log(`${dates.length + guessed.length + 6} share pages`)

import { bars } from '../components/Barcode'
import type { Airports, Flight, Kind } from '../types'
import { airline, cityOnly, clock, code, dayOffset, delayText, groundMin, hm, index1, issueNo, longDate, passDate, pctText, status } from './format'

export type Format = 'portrait' | 'square'
export interface PassImage { id: string; f: Flight; air: Airports; date: string; kind: Kind; issue?: number; total: number; line: string }
const INK = '#151614', PAPER = '#F2EBD9', AMBER = '#FFB000', RED = '#D94335', FADED = '#5C574A', DIM = '#A9A493'

/** Drawn directly on canvas: no DOM capture, so it is identical in every browser. */
export async function drawPass(p: PassImage, format: Format): Promise<Blob> {
  await Promise.all(['800 40px Sign', '600 40px Sign', '700 30px Mono', '600 20px Archivo'].map((x) => document.fonts.load(x)))
  const W = 1080, H = format === 'portrait' ? 1350 : 1080, tall = format === 'portrait'
  const cv = Object.assign(document.createElement('canvas'), { width: W, height: H })
  const c = cv.getContext('2d')!
  const { f } = p
  const text = (s: string, x: number, y: number, font: string, color = INK, align: CanvasTextAlign = 'left', max?: number) => {
    c.font = font; c.fillStyle = color; c.textAlign = align; c.fillText(s, x, y, max)
  }
  const label = (s: string, x: number, y: number, color = FADED, align: CanvasTextAlign = 'left') => {
    c.letterSpacing = '2.5px'; text(s.toUpperCase(), x, y, '600 19px Archivo', color, align); c.letterSpacing = '0px'
  }

  c.fillStyle = INK; c.fillRect(0, 0, W, H)
  text('SOMEONE HAD IT WORSE', 60, 104, '800 78px Sign', AMBER)
  label(p.issue ? `Issue No. ${issueNo(p.issue)}` : 'Flight report', W - 60, 74, DIM, 'right')
  label(longDate(p.date), W - 60, 102, DIM, 'right')

  // The line people will actually read
  let y = 172
  c.font = '600 46px Sign'
  for (const ln of wrap(c, p.line, W - 120).slice(0, 2)) { text(ln, 60, y, '600 46px Sign', PAPER); y += 48 }

  const top = tall ? 270 : 252, bottom = H - (tall ? 90 : 56), L = 60, R = W - 60
  const perf = bottom - (tall ? 330 : 264)
  c.fillStyle = PAPER
  c.beginPath(); c.rect(L, top, R - L, bottom - top)
  for (const x of [L, R]) { c.moveTo(x + 20, perf); c.arc(x, perf, 20, 0, 7) }
  c.fill('evenodd')
  c.fillStyle = INK
  for (const x of [L, R]) { c.beginPath(); c.arc(x, perf, 20, 0, 7); c.fill() }
  for (let x = L + 34; x < R - 28; x += 16) { c.beginPath(); c.arc(x, perf, 3.4, 0, 7); c.fill() }

  c.fillStyle = AMBER; c.fillRect(L, top, R - L, 66)
  text(airline(f.al).toUpperCase(), L + 34, top + 48, '800 44px Sign')
  text(p.kind === 'demonstration' ? 'SPECIMEN' : 'BOARDING PASS', R - 34, top + 47, '800 36px Sign', INK, 'right')

  const city = (k: string) => cityOnly(p.air[k]?.[3]) || k
  const ry = top + (tall ? 290 : 246), big = tall ? 218 : 180
  label(city(f.o), L + 34, top + 108); label(city(f.d), R - 34, top + 108, FADED, 'right')
  text(f.o, L + 28, ry, `800 ${big}px Sign`); text(f.d, R - 28, ry, `800 ${big}px Sign`, INK, 'right')
  const ax = 395, bx = 685, ay = ry - big * .34
  c.fillStyle = INK
  for (let x = ax; x <= bx; x += 20) if (Math.abs(x - 540) > 44) { c.beginPath(); c.arc(x, ay, 4.5, 0, 7); c.fill() }
  c.save(); c.translate(540, ay); c.rotate(Math.PI / 2); c.scale(1.5, 1.5); c.translate(-24, -24)
  c.fill(new Path2D('M44 30 28 20.500V9c0-2.500-1.800-5-4-5s-4 2.500-4 5v11.500L4 30v4l16-4.500V39l-5 3.500V45l9-2 9 2v-2.500L28 39v-9.500L44 34z')); c.restore()

  const tm = (m: number | null) => (m == null ? 'NOT RECORDED' : clock(m)! + (dayOffset(m) > 0 ? ` +${dayOffset(m)}` : ''))
  const g = groundMin(f)
  const cells: [string, string, string?][] = [
    ['Flight', code(f)], ['Date', passDate(p.date)], ['Outcome', delayText(f), ['ON TIME', 'EARLY'].includes(status(f)) ? INK : RED],
    ['Due out', tm(f.sched_dep)], f.cancelled ? ['Left', 'NEVER'] : ['Took off', tm(f.wheels_off)], f.arr == null ? ['Arrived', 'NO'] : ['Arrived', tm(f.arr)],
    ...(tall ? ([['Airborne', f.air == null ? 'NOT RECORDED' : hm(f.air).toUpperCase()], ['On ground, off gate', g == null ? 'NOT RECORDED' : hm(g).toUpperCase()],
      f.div_airports.length ? ['Also visited', f.div_airports.map(city).join(', ').toUpperCase()] : ['Due in', tm(f.sched_arr)]] as [string, string][]) : []),
  ]
  const gy = ry + (tall ? 62 : 50), gap = tall ? 98 : 88
  c.fillRect(L + 34, gy - 32, R - L - 68, 3)
  cells.forEach(([k, v, col], i) => {
    const x = L + 34 + (i % 3) * 305, yy = gy + Math.floor(i / 3) * gap
    label(k, x, yy + 6); text(v, x, yy + 54, '800 46px Sign', col ?? INK, 'left', 285)
  })

  label('Misery index', L + 34, perf + 52)
  text(index1(f.misery), L + 28, perf + (tall ? 214 : 194), `800 ${tall ? 200 : 172}px Sign`)
  const sx = L + 440
  label(p.kind === 'demonstration' ? 'This is' : 'Worse than', sx, perf + 52)
  text(p.kind === 'demonstration' ? 'A demonstration' : f.pct == null ? '-' : pctText(f.pct), sx, perf + 118, '800 74px Sign', INK, 'left', 440)
  label(p.kind === 'demonstration' ? 'Not an official record' : `of ${p.total.toLocaleString()} flights that day`, sx, perf + 152)
  const b = bars(p.date + p.id), unit = (R - 34 - sx) / b.reduce((a, n) => a + n, 0)
  let bxx = sx; const by = perf + 176, bh = (tall ? 262 : 214) - 176 + 6
  c.fillStyle = INK
  b.forEach((w, i) => { if (i % 2 === 0) c.fillRect(bxx, by, w * unit, bh); bxx += w * unit })
  label('Thank you for your patience.', L + 34, bottom - 26)
  label(p.kind === 'demonstration' ? 'Demonstration data' : 'Data: US DOT, BTS', R - 34, bottom - 26, p.kind === 'demonstration' ? RED : FADED, 'right')
  if (tall) label('Did anyone have it worse than you today?', W / 2, H - 38, DIM, 'center')
  return new Promise((ok, no) => cv.toBlob((x) => (x ? ok(x) : no(new Error('canvas export failed'))), 'image/png'))
}

function wrap(c: CanvasRenderingContext2D, s: string, w: number): string[] {
  const out: string[] = []; let line = ''
  for (const word of s.split(' ')) {
    if (line && c.measureText(`${line} ${word}`).width > w) { out.push(line); line = word } else line = line ? `${line} ${word}` : word
  }
  return [...out, line]
}

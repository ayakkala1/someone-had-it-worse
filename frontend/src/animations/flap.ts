/**
 * One split-flap cell, driven imperatively. A board has about a hundred cells
 * turning at once, so React renders the cell once and stays out of the way.
 */
const DRUM = ' ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789→.,:/\'-&'
const STEP = 48

interface Cell { t: HTMLElement; u: HTMLElement; ft: HTMLElement; fu: HTMLElement }
const letters = (el: HTMLElement): Cell => {
  const [t, u, ft, fu] = [...el.children] as HTMLElement[]
  return { t, u, ft, fu }
}
const put = (i: HTMLElement, c: string) => { i.firstElementChild!.textContent = c; i.classList.toggle('arrow', c === '→') }

export function setCell(el: HTMLElement, c: string) {
  const x = letters(el)
  for (const a of el.getAnimations({ subtree: true })) a.cancel()
  put(x.t, c); put(x.u, c)
  x.ft.style.visibility = x.fu.style.visibility = 'hidden'
  el.dataset.c = c
}

/** The last few stops on the drum before the target, as a real mechanism would show. */
function path(from: string, to: string, turns: number): string[] {
  if (from === to && turns === 0) return []
  const end = Math.max(0, DRUM.indexOf(to))
  const out: string[] = []
  for (let i = turns; i > 0; i--) out.push(DRUM[(end - i + DRUM.length * 2) % DRUM.length])
  return [...out, to]
}

export function turnCell(el: HTMLElement, to: string, turns: number, delay: number, signal: AbortSignal): Promise<void> {
  return new Promise((done) => {
    const x = letters(el)
    const stops = path(el.dataset.c ?? ' ', to, turns)
    let i = 0
    const timer = setTimeout(next, delay)
    signal.addEventListener('abort', () => { clearTimeout(timer); setCell(el, to); done() }, { once: true })
    function next() {
      if (signal.aborted) return
      if (i >= stops.length) return done()
      const prev = el.dataset.c ?? ' ', c = stops[i++]
      const last = i === stops.length, d = last ? STEP * 1.7 : STEP
      put(x.t, c); put(x.u, prev); put(x.ft, prev); put(x.fu, c)
      x.ft.style.visibility = x.fu.style.visibility = 'visible'
      x.ft.animate([{ transform: 'rotateX(0)', filter: 'brightness(1)' }, { transform: 'rotateX(-90deg)', filter: 'brightness(.45)' }], { duration: d / 2, easing: 'ease-in', fill: 'forwards' })
      const a = x.fu.animate(
        [{ transform: 'rotateX(90deg)', filter: 'brightness(1.5)' }, { transform: 'rotateX(0)', filter: 'brightness(1)', offset: last ? .7 : 1 }, ...(last ? [{ transform: 'rotateX(14deg)', offset: .85 }, { transform: 'rotateX(0)' }] : [])],
        { duration: d / 2, delay: d / 2, easing: 'ease-out', fill: 'both' })
      a.onfinish = () => { if (signal.aborted) return; setCell(el, c); next() }
    }
  })
}

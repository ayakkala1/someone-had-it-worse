/** Decoration derived from the flight id, so every pass has its own. Not scannable. */
export function bars(seed: string, n = 64): number[] {
  let h = 2166136261
  return Array.from({ length: n }, (_, i) => {
    h = Math.imul(h ^ seed.charCodeAt(i % seed.length) ^ i, 16777619)
    return 1 + ((h >>> 13) % 4)
  })
}
export function Barcode({ seed, vertical, className }: { seed: string; vertical?: boolean; className?: string }) {
  const b = bars(seed), total = b.reduce((a, c) => a + c, 0)
  let at = 0
  const d = b.map((w, i) => { const s = at; at += w; return i % 2 ? '' : vertical ? `M0 ${s}h40v${w}H0z` : `M${s} 0h${w}v40H${s}z` }).join('')
  return <svg className={className} viewBox={vertical ? `0 0 40 ${total}` : `0 0 ${total} 40`} preserveAspectRatio="none" aria-hidden><path d={d} fill="currentColor" /></svg>
}

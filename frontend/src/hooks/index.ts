import { useEffect, useRef, useState, useSyncExternalStore } from 'react'

const media = (q: string) => () => {
  const m = matchMedia(q)
  return useSyncExternalStore((f) => { m.addEventListener('change', f); return () => m.removeEventListener('change', f) }, () => m.matches)
}
export const useReducedMotion = media('(prefers-reduced-motion: reduce)')
export const useNarrow = media('(max-width: 767px)')

/** True once the element has been on screen. */
export function useSeen<T extends Element>(margin = '0px 0px -15% 0px') {
  const ref = useRef<T>(null)
  const [seen, set] = useState(false)
  useEffect(() => {
    if (!ref.current || seen) return
    const o = new IntersectionObserver(([e]) => { if (e.isIntersecting) { set(true); o.disconnect() } }, { rootMargin: margin })
    o.observe(ref.current)
    return () => o.disconnect()
  }, [seen, margin])
  return [ref, seen] as const
}

export const useTitle = (t: string) => useEffect(() => { document.title = t }, [t])

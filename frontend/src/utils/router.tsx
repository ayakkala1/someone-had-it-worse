import { useSyncExternalStore, type AnchorHTMLAttributes, type MouseEvent } from 'react'

const BASE = import.meta.env.BASE_URL.replace(/\/$/, '')
const EVT = 'shiw:navigate'

export const href = (path: string) => BASE + path
const read = () => decodeURIComponent(location.pathname.slice(BASE.length)).replace(/\/$/, '') || '/'

export function navigate(path: string) {
  history.pushState(null, '', href(path))
  dispatchEvent(new Event(EVT))
  scrollTo({ top: 0, behavior: 'instant' })
}

export const usePath = () =>
  useSyncExternalStore((f) => {
    addEventListener('popstate', f); addEventListener(EVT, f)
    return () => { removeEventListener('popstate', f); removeEventListener(EVT, f) }
  }, read)

export function Link({ to, onClick, ...p }: { to: string } & AnchorHTMLAttributes<HTMLAnchorElement>) {
  return <a {...p} href={href(to)} onClick={(e: MouseEvent<HTMLAnchorElement>) => {
    onClick?.(e)
    if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button) return
    e.preventDefault(); navigate(to)
  }} />
}

import type { ReactNode, SVGProps } from 'react'

/** Airport pictograms drawn on a 48-unit square, solid fill, in the 1970s manner. */
const P: Record<string, ReactNode> = {
  plane: <path d="M44 30 28 20.500V9c0-2.500-1.800-5-4-5s-4 2.500-4 5v11.500L4 30v4l16-4.500V39l-5 3.500V45l9-2 9 2v-2.500L28 39v-9.500L44 34z" />,
  scenic_route: <><path d="M4 40c10 0 6-12 16-12s6 8 14 8 8-14 2-16" fill="none" stroke="currentColor" strokeWidth="4" strokeDasharray="6 3" /><path d="m30 22 8-12 6 14z" /><circle cx="10" cy="12" r="5" /></>,
  boomerang: <path d="M24 6a18 18 0 1 0 18 18h-6a12 12 0 1 1-12-12v7l12-10L24-1z" transform="translate(0 2)" />,
  false_hope: <><path d="M24 4a20 20 0 1 0 0 40 20 20 0 0 0 0-40zm0 5a15 15 0 1 1 0 30 15 15 0 0 1 0-30z" /><path d="M22 14h4v9l7 4-2 3.500-9-5z" /></>,
  hotel: <><path d="M4 12h5v14h35v14h-5v-6H9v6H4z" /><circle cx="15" cy="20" r="4" /><path d="M21 16h15a8 8 0 0 1 8 8H21z" /></>,
  driven: <path d="M10 14 7 24l-3 2v12h6v4h6v-4h16v4h6v-4h6V26l-3-2-3-10q-1-3-4-3H14q-3 0-4 3zm4 1h20l2.500 8h-25zM11 28a3 3 0 1 1 0 6 3 3 0 0 1 0-6zm26 0a3 3 0 1 1 0 6 3 3 0 0 1 0-6z" />,
  vacation: <><path d="M23 18c-2-8-10-10-16-6 6 0 10 2 13 6-6-2-12 0-14 7 5-4 10-5 15-4-2 8-4 15-5 21h7c0-6 0-13 1-20 5 1 8 4 10 9 2-7-2-12-8-13 5-2 9-1 14 2-2-7-11-9-17-2z" /><path d="M4 42h40v3H4z" /></>,
  betrayal: <><path d="M4 8h40v24H4z" /><path d="m17 13 14 14m0-14L17 27" stroke="var(--bg,#151614)" strokeWidth="4" /><path d="M10 36h4v8h-4zm24 0h4v8h-4z" /></>,
  nowhere_fast: <><path d="M4 38h40v4H4z" /><path d="M4 26c4-3 8-3 10 0l12-1-9-11h5l14 10 6-1c3 0 5 2 5 4 0 3-3 5-7 5H12c-5 0-8-2-8-6z" /></>,
  lucky: <path d="M24 23c-9-2-14-6-14-11 0-6 8-8 12-1l2 4 2-4c4-7 12-5 12 1 0 5-5 9-14 11zm0 2c9 2 14 6 14 11 0 6-8 8-12 1l-1-3 4 11h-4l-3-13c-3 7-12 8-12 1 0-4 5-7 14-8z" />,
  bag: <path d="M17 12V7q0-3 3-3h8q3 0 3 3v5h7q4 0 4 4v22q0 4-4 4H10q-4 0-4-4V16q0-4 4-4zm4 0h6V8h-6z" />,
  search: <path d="M20 4a16 16 0 1 0 9.500 28.900L41 44.400l3.400-3.400-11.500-11.500A16 16 0 0 0 20 4zm0 5a11 11 0 1 1 0 22 11 11 0 0 1 0-22z" />,
}
export function Picto({ name, ...p }: { name: string } & SVGProps<SVGSVGElement>) {
  return <svg viewBox="0 0 48 48" fill="currentColor" aria-hidden {...p}>{P[name]}</svg>
}

/** Side-on aircraft, for infographics. Nose to the right. */
export const SIDE_PLANE = 'M2 14C6 10 14 10 20 10h34c8 0 14 3 16 7-3 3-10 4-16 4H16C8 21 3 19 2 14zM3 13 0 1h6l9 10zM30 17 18 30h7l18-13z'

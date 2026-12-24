import { motion } from 'motion/react'
import { Art } from '../illustrations/Art'
import type { Airports, Flight } from '../types'
import { context, insight } from '../utils/story'

const PANELS = [
  { bg: 'var(--color-delayed)', ink: 'var(--color-terminal)' }, { bg: 'var(--color-paper)', ink: 'var(--color-terminal)' },
  { bg: 'var(--color-charcoal)', ink: 'var(--color-amber)' }, { bg: 'var(--color-amber)', ink: 'var(--color-terminal)' }, { bg: 'var(--color-terminal)', ink: 'var(--color-paper)' },
]

export function Perspective({ f, date, air }: { f: Flight; date: string; air: Airports }) {
  if (!f.px.length) return null
  const ctx = context(f, date, air)
  return (
    <section aria-label="Putting things into perspective">
      {f.px.map((r, i) => {
        const x = insight(r, ctx), p = PANELS[i % PANELS.length]
        const size = x.figure.length > 13 ? 'text-[clamp(3rem,8vw,6.5rem)]' : x.figure.length > 5 ? 'text-[clamp(5rem,13vw,11.5rem)]' : 'text-[clamp(6.5rem,21vw,17rem)]'
        return (
          <div key={x.key} style={{ background: p.bg, color: p.ink, '--panel': p.bg } as React.CSSProperties} className="overflow-hidden py-16 sm:py-24">
            <div className="wrap">
              {i === 0 && <h2 className="mb-10 text-3xl uppercase sm:text-4xl">Putting things into perspective</h2>}
              <div className="grid items-end gap-10 md:grid-cols-[1.45fr_1fr] md:gap-16">
                <motion.div initial={{ y: 40, opacity: .001 }} whileInView={{ y: 0, opacity: 1 }} viewport={{ once: true, margin: '0px 0px -15% 0px' }} transition={{ duration: .5, ease: [.2, .8, .2, 1] }}>
                  <p className={`sign uppercase ${size}`}>{x.figure}</p>
                  <p className="mt-5 max-w-[30ch] text-[clamp(1.375rem,2.6vw,2.125rem)] font-medium leading-[1.2]">{x.text}</p>
                </motion.div>
                <Art kind={x.art} f={f} date={date} params={x.params} />
              </div>
            </div>
          </div>
        )
      })}
    </section>
  )
}

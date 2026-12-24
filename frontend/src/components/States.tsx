import type { ReactNode } from 'react'
import { FlapWord } from './Flaps'

export function Notice({ word, title, children }: { word: string; title: string; children?: ReactNode }) {
  return (
    <section className="wrap grid min-h-[60dvh] content-center gap-6 py-20">
      <FlapWord text={word} cols={Math.max(word.length, 9)} ink="var(--color-delayed)" className="w-full max-w-xl" />
      <h1 className="text-5xl uppercase sm:text-7xl">{title}</h1>
      <div className="max-w-[55ch] space-y-4 text-dim">{children}</div>
    </section>
  )
}
export const Loading = () => <div role="status" className="wrap grid min-h-[70dvh] content-center"><p className="label text-dim">Consulting the record</p></div>

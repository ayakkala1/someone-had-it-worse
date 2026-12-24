import { Picto } from '../illustrations/Pictograms'
import type { Report } from '../types'
import { splitId } from '../utils/format'
import { Link } from '../utils/router'
import { FlapWord } from './Flaps'

export const AWARD: Record<string, [name: string, why: string]> = {
  scenic_route: ['The Scenic Route', 'Longest taxi before takeoff'],
  boomerang: ['The Boomerang', 'Took off, came back'],
  false_hope: ['False Hope', 'Most revised departure'],
  hotel: ['Should’ve Gotten a Hotel', 'Worst arrival in the small hours'],
  driven: ['Should’ve Driven', 'Worst case for flying at all'],
  vacation: ['Unexpected Vacation', 'Latest arrival after a diversion'],
  betrayal: ['The Ultimate Betrayal', 'Longest time out before cancellation'],
  nowhere_fast: ['Going Nowhere Fast', 'Longest trip away from the gate and back'],
  lucky: ['The Lucky Bastard', 'Earliest arrival'],
}

export function Awards({ report }: { report: Report }) {
  if (!report.awards.length) return null
  const at = report.kind === 'demonstration' ? 'demo' : report.date
  return (
    <section className="wrap py-20 sm:py-28">
      <h2 className="section-title">The Daily Misery Awards</h2>
      <p className="mt-4 max-w-[50ch] text-dim">Presented in absentia. Select a recipient for the full report.</p>
      <ul className="board mt-10 divide-y divide-steel">
        {report.awards.map(([key, id, metric]) => {
          const good = key === 'lucky', [, o, d] = id.split('-')
          return (
            <li key={key} className="rowlink grid grid-cols-[2.25rem_1fr] items-center gap-x-4 gap-y-3 px-4 py-4 sm:px-7 lg:grid-cols-[2.75rem_1.15fr_1.5fr_10.5rem]">
              <Picto name={key} className={`w-full ${good ? 'text-ontime' : 'text-amber'}`} />
              <div><Link to={`/flight/${at}/${id}`} className="sign text-[1.75rem] uppercase after:absolute after:inset-0 sm:text-4xl">{AWARD[key][0]}</Link><p className="text-sm text-dim">{AWARD[key][1]}</p></div>
              <FlapWord text={`${splitId(id).padEnd(8)} ${o}→${d}`} cols={16} className="col-span-2 lg:col-span-1" />
              <p className={`col-span-2 font-mono text-[.9375rem] font-bold uppercase lg:col-span-1 lg:text-right ${good ? 'text-ontime' : 'text-delayed'}`}>{metric}</p>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

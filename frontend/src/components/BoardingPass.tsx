import type { ReactNode } from 'react'
import { Picto } from '../illustrations/Pictograms'
import type { Airports, Flight, Kind, Num } from '../types'
import { airline, cityOnly, clock, code, dayOffset, delayText, groundMin, hm, index1, issueNo, passDate, status } from '../utils/format'
import { Barcode } from './Barcode'

const Field = ({ k, children, big, className = '' }: { k: string; children: ReactNode; big?: boolean; className?: string }) => (
  <div className={className}>
    <dt className="label text-faded">{k}</dt>
    <dd className={big ? 'sign text-[1.75rem] sm:text-4xl' : 'font-mono text-[.9375rem] font-bold leading-tight sm:text-base'}>{children}</dd>
  </div>
)

const Time = ({ m }: { m: Num }) => m == null ? <>Not recorded</> : <>{clock(m)}{dayOffset(m) > 0 && <sup className="ml-1 text-[.65em] text-cancelled">+{dayOffset(m)}</sup>}</>

export function passFields(f: Flight): [string, Num][] {
  return ([
    ['Scheduled departure', f.sched_dep], ['Gate departure', f.dep], ['Takeoff', f.wheels_off],
    ['Scheduled arrival', f.sched_arr], ['Gate arrival', f.arr],
  ] as [string, Num][]).filter(([, v], i) => v != null || i === 0)
}

export function BoardingPass({ id, f, air, date, kind, issue, total }: { id: string; f: Flight; air: Airports; date: string; kind: Kind; issue?: number; total: number }) {
  const city = (c: string) => cityOnly(air[c]?.[3]) || c
  const ground = groundMin(f), good = ['ON TIME', 'EARLY'].includes(status(f))
  return (
    <article aria-label={`Boarding pass for ${code(f)}`} className="paper torn relative mx-auto grid w-full max-w-[28rem] shadow-[0_2.5rem_4rem_-1.5rem_#000] lg:max-w-none lg:grid-cols-[1fr_auto_17.5rem]">
      <div className="min-w-0">
        <header className="on-amber flex items-center justify-between gap-4 bg-amber px-6 py-3 sm:px-8">
          <span className="sign flex items-center gap-3 whitespace-nowrap text-xl uppercase sm:text-3xl"><Picto name="plane" className="h-5 rotate-90 sm:h-6" />{airline(f.al)}</span>
          <span className="sign whitespace-nowrap text-base uppercase sm:text-2xl">Boarding pass</span>
        </header>
        <div className="px-6 py-6 sm:px-8 sm:py-7">
          <div className="grid grid-cols-[auto_1fr_auto] items-end gap-3 sm:gap-6">
            <div><p className="label text-faded">{city(f.o)}</p><p className="sign text-[clamp(3.5rem,17.5vw,6.5rem)] lg:text-[8.5rem]">{f.o}</p></div>
            <div className="mb-4 flex items-center gap-2 lg:mb-7"><span className="h-0 flex-1 border-t-4 border-dotted border-terminal" /><Picto name="plane" className="h-7 shrink-0 rotate-90 lg:h-10" /><span className="h-0 flex-1 border-t-4 border-dotted border-terminal" /></div>
            <div className="text-right"><p className="label text-faded">{city(f.d)}</p><p className="sign text-[clamp(3.5rem,17.5vw,6.5rem)] lg:text-[8.5rem]">{f.d}</p></div>
          </div>
          <dl className="mt-6 grid grid-cols-2 gap-x-6 gap-y-4 border-t-2 border-terminal pt-4 sm:grid-cols-3">
            <Field k="Flight" big>{code(f)}</Field>
            <Field k="Date" big>{passDate(date)}</Field>
            <Field k="Outcome" big className={`col-span-2 sm:col-span-1 ${good ? '' : 'text-cancelled'}`}>{delayText(f)}</Field>
            {passFields(f).map(([k, v]) => <Field key={k} k={k}><Time m={v} /></Field>)}
            {f.div_airports.length > 0 && <Field k={f.rank == null ? 'Landed at' : 'Also visited'}>{f.div_airports.map(city).join(', ')}</Field>}
            {f.air != null && <Field k="Airborne">{hm(f.air)}</Field>}
            {ground != null && <Field k="On the ground, off the gate">{hm(ground)}</Field>}
          </dl>
        </div>
      </div>
      <div className="perf-v hidden self-stretch lg:block" /><div className="perf-h lg:hidden" />
      <div className="flex flex-col lg:min-h-full">
        <div className="hidden bg-amber px-6 py-3 lg:block"><span className="sign text-3xl uppercase">{code(f)}</span></div>
        <div className="flex flex-1 flex-col gap-4 px-6 py-5">
          <dl className="grid grid-cols-2 gap-4">
            {f.rank != null && <div className="col-span-2"><dt className="label text-faded">Misery index</dt><dd className="sign text-[6.5rem] tabular-nums">{index1(f.misery)}<span className="text-3xl text-faded"> /100</span></dd></div>}
            {kind === 'demonstration' ? <Field k="Record">Not official</Field> : f.rank != null ? <Field k="Rank that day" big>{f.rank.toLocaleString()}<span className="block whitespace-nowrap font-sans text-xs font-semibold tracking-normal text-faded">of {total.toLocaleString()}</span></Field>
              : <Field k="Rank that day" className="col-span-2">Not ranked</Field>}
            {issue && <Field k="Issue" big>No. {issueNo(issue)}</Field>}
          </dl>
          {kind === 'demonstration' && <p className="sign mt-1 -rotate-6 self-center border-4 border-cancelled px-3 pb-1 pt-1.5 text-2xl uppercase text-cancelled">The original</p>}
          <Barcode seed={date + id} className="mt-auto h-14 w-full" />
          {f.rank != null && <p className="label text-faded">Thank you for your patience.</p>}
        </div>
      </div>
    </article>
  )
}

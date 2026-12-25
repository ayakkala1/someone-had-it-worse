import type { Site } from '../App'
import { Loading, Notice } from '../components/States'
import { useTitle } from '../hooks'
import type { Diversion, Diversions, Num } from '../types'
import { getJSON, useLoad } from '../utils/data'
import { airline, cityOnly, clock, dayOffset, fullDate } from '../utils/format'

/* A diversion may have been someone's emergency. This page states facts and makes no jokes. */
const at = (m: Num) => m != null && <>{clock(m)}{dayOffset(m) > 0 && <span className="text-dim"> +{dayOffset(m)} day{dayOffset(m) > 1 && 's'}</span>}</>

export function DiversionsPage({ site: { air } }: { site: Site }) {
  useTitle('Diverted flights | Someone Had It Worse')
  const v = useLoad(() => getJSON<Diversions>('live/diversions.json'), [])
  if (v.state === 'loading') return <Loading />
  if (v.state !== 'ready') return (
    <Notice word={v.state === 'missing' ? 'No data' : 'Error'} title={v.state === 'missing' ? 'No recent diversions to show.' : 'The list did not load.'}>
      <p>{v.state === 'missing' ? 'This page needs a full week of aircraft tracks before it can tell where each flight was meant to go.' : 'Reload the page to try again.'}</p>
    </Notice>
  )
  const { date, flights, source, source_url } = v.data
  const city = (c: string) => cityOnly(air[c]?.[3]) || c
  const place = (c: string) => <><b className="font-mono">{c}</b> <span className="text-dim">{city(c)}</span></>
  const then = (f: Diversion) => f.onward_off != null
    ? <>Left for {city(f.to)} at {at(f.onward_off)}, landed {at(f.onward_on)}</>
    : 'The aircraft has flown again since'
  return (
    <div className="wrap py-14 sm:py-20">
      <h1 className="section-title">Diverted flights</h1>
      <p className="mt-6 text-xl font-semibold"><time dateTime={date}>{fullDate(date)}</time></p>
      <p className="mt-4 max-w-[62ch] text-dim">US airline flights that landed somewhere other than their usual destination, or came back to where they started. The tracks do not say why. These flights are not scored or ranked.</p>
      {flights.length === 0 ? <p className="mt-12 text-xl">We found no diverted flights that day. Some may be missing.</p> : (
        <ul className="mt-12 border-t border-steel">
          {flights.map((f) => (
            <li key={`${f.al}${f.fl}${f.o}${f.off}`} className="grid gap-x-8 gap-y-3 border-b border-steel py-6 md:grid-cols-[13rem_1fr_1fr]">
              <div><h2 className="sign text-4xl">{f.al} {f.fl}</h2><p className="text-sm text-dim">{airline(f.al)}</p></div>
              <dl className="grid grid-cols-[6.5rem_1fr] content-start gap-y-1"><dt className="text-dim">From</dt><dd>{place(f.o)}</dd><dt className="text-dim">Headed to</dt><dd>{place(f.to)}</dd><dt className="text-dim">Landed at</dt><dd>{place(f.at)}</dd></dl>
              <dl className="grid grid-cols-[6.5rem_1fr] content-start gap-y-1"><dt className="text-dim">Took off</dt><dd>{at(f.off)}</dd><dt className="text-dim">Landed</dt><dd>{at(f.landed)}</dd><dt className="text-dim">Afterwards</dt><dd>{then(f)}</dd></dl>
            </li>
          ))}
        </ul>
      )}
      <section className="mt-14 max-w-[62ch] space-y-4 text-[.9375rem] text-dim">
        <h2 className="text-3xl uppercase text-paper">About this list</h2>
        <p>It is worked out from aircraft tracks collected by volunteers at <a href={source_url} className="text-paper underline underline-offset-4">{source}</a>, not from airline records. In checks against official records for two October days, nearly every flight listed was a real diversion, but about half of all diversions were missing.</p>
        <p>We leave out flights that signalled an emergency, and any whose aircraft has not flown since. Regional flights appear under the airline that flew them, which may not be the one on the ticket. Times are local to each airport, and are takeoffs and landings, not gate times.</p>
      </section>
    </div>
  )
}

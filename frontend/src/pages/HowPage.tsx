import type { ReactNode } from 'react'
import type { Site } from '../App'
import { useTitle } from '../hooks'
import { SIDE_PLANE } from '../illustrations/Pictograms'
import { index1 } from '../utils/format'
import { Link } from '../utils/router'

/* Safety-card figures: flat fills, heavy outlines, one instruction each. */
const S = { stroke: '#151614', strokeWidth: 5, strokeLinejoin: 'round' as const, strokeLinecap: 'round' as const }
const Head = ({ x, y }: { x: number; y: number }) => <circle cx={x} cy={y} r="15" fill="#F2EBD9" {...S} />
const Plane = ({ x, y, s = 1.7, fill = '#F2EBD9' }: { x: number; y: number; s?: number; fill?: string }) => <path d={SIDE_PLANE} transform={`translate(${x} ${y}) scale(${s})`} fill={fill} stroke="#151614" strokeWidth={4 / s} strokeLinejoin="round" />
const Arrow = ({ d }: { d: string }) => <path d={d} fill="none" stroke="#D94335" strokeWidth="9" markerEnd="url(#a)" />
const FIG: Record<string, ReactNode> = {
  delay: <><rect x="20" y="20" width="84" height="84" fill="#FFB000" {...S} /><path d="M62 36v28l20 12" fill="none" {...S} strokeWidth="8" /><Head x={190} y={70} /><path d="M168 150v-36q0-22 22-22t22 22v36z" fill="#EF662F" {...S} /><path d="M150 150h80v18h-80zM156 168v22M224 168v22" fill="#A9A493" {...S} /><Arrow d="M112 40q40-26 62 6" /></>,
  ground: <><path d="M10 176h260" {...S} /><Plane x={56} y={104} s={2.1} /><path d="M20 176q20-14 40 0" fill="none" {...S} /><rect x="184" y="20" width="76" height="50" fill="#FFB000" {...S} /><path d="M200 45h44" {...S} strokeWidth="8" /><Arrow d="M50 60H140" /></>,
  gate_return: <><rect x="10" y="70" width="70" height="110" fill="#A9A493" {...S} /><path d="M80 104h34v28H80z" fill="#FFB000" {...S} /><Plane x={128} y={108} s={1.7} /><Arrow d="M240 88C220 30 140 24 112 62" /><path d="M10 180h260" {...S} /></>,
  diversion: <><path d="M24 164H250" stroke="#151614" strokeWidth="4" strokeDasharray="2 12" strokeLinecap="round" /><circle cx="24" cy="164" r="11" fill="#719A69" {...S} /><circle cx="250" cy="164" r="11" fill="#F2EBD9" {...S} /><circle cx="196" cy="46" r="11" fill="#D94335" {...S} /><Arrow d="M34 148Q90 60 172 48" /><Plane x={66} y={26} s={1} /></>,
  overnight: <><rect x="10" y="14" width="260" height="110" fill="#242522" {...S} /><path d="M214 32a30 30 0 1 0 28 44 26 26 0 0 1-28-44z" fill="#FFB000" /><path d="M20 176v-34h200v34M20 158h200" fill="#A9A493" {...S} /><Head x={48} y={126} /><path d="M66 142q50-28 140 0z" fill="#EF662F" {...S} /></>,
  cancelled: <><rect x="30" y="20" width="220" height="110" fill="#242522" {...S} /><path d="M50 48h110M50 76h140M50 104h84" stroke="#FFB000" strokeWidth="9" /><path d="M96 22l88 106M184 22 96 128" stroke="#D94335" strokeWidth="14" /><Head x={140} y={160} /></>,
}

function Panel({ n, title, fig, children, ok }: { n: number; title: string; fig: string; children: ReactNode; ok?: string }) {
  return (
    <li className="grid content-start gap-4 border-[3px] border-terminal p-4 sm:p-5">
      <div className="flex items-start justify-between gap-3"><h3 className="text-[2rem] uppercase">{title}</h3><span className="sign grid h-11 w-11 shrink-0 place-items-center rounded-full bg-terminal text-2xl text-paper">{n}</span></div>
      <svg viewBox="0 0 280 200" className="w-full bg-[#dcd4be]" aria-hidden><defs><marker id="a" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="3" markerHeight="3" orient="auto"><path d="M0 0l10 5-10 5z" fill="#D94335" /></marker></defs>{FIG[fig]}</svg>
      <div className="space-y-2 text-[.9688rem] leading-snug">{children}</div>
      {ok && <p className="label mt-auto border-t border-terminal/40 pt-3 text-faded">{ok}</p>}
    </li>
  )
}

export function HowPage({ site }: { site: Site }) {
  useTitle('How it works | Someone Had It Worse')
  const c = site.meta.scoring, w = (n: number) => `Can take up to ${Math.round(n * 100)}% of what is left`
  return (
    <div className="on-paper paper">
      <div className="wrap py-14 sm:py-20">
        <div className="flex flex-wrap items-end justify-between gap-8 border-b-[3px] border-terminal pb-8">
          <h1 className="text-[clamp(3.5rem,11vw,9rem)] uppercase">For your dissatisfaction</h1>
          <p className="max-w-[34ch] text-lg font-medium">Please study this card carefully before complaining. It explains how the Misery Index turns a bad day into a number.</p>
        </div>
        <div className="grid gap-10 py-14 lg:grid-cols-[1.1fr_1fr] lg:gap-20">
          <div className="max-w-[62ch] space-y-4 text-lg">
            <h2 className="text-5xl uppercase">Start with a perfect day</h2>
            <p>Every flight begins with 100 points of goodwill. Each misfortune removes a share of whatever goodwill remains. What is gone at the end is the Misery Index.</p>
            <p>So the first three hours hurt more than the next three, no score can pass 100, and a run of separate insults on a short flight can outrank one long delay across the country. It is a measure of inconvenience, not danger.</p>
          </div>
          <div className="self-center bg-terminal p-6 text-paper sm:p-8"><p className="font-mono text-[.9375rem] leading-loose sm:text-lg">misery = 100 × (1 − goodwill)<br />goodwill = (1 − <span className="text-delayed">late</span>) × (1 − <span className="text-delayed">stuck</span>)<br /><span className="pl-[6.6em]">× (1 − <span className="text-delayed">returned</span>) × ...</span></p></div>
        </div>
        <ol className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          <Panel n={1} title="Arrive late" fig="delay" ok={w(c.delay.weight)}><p>We count how late you reached the gate, and how that compares with the flight you bought. The minutes count for {Math.round(c.delay.absolute_share * 100)}% of this and the proportion for the rest.</p><p>Three hours late on a one-hour flight is worse than on a six-hour one. The first {c.delay.grace_min} minutes are free.</p></Panel>
          <Panel n={2} title="Remain seated" fig="ground" ok={w(c.ground.weight)}><p>Time shut in the aircraft without flying: taxiing beyond what is normal for that airport, and any stint away from the gate that did not end in the air.</p></Panel>
          <Panel n={3} title="Return to the gate" fig="gate_return" ok={w(c.gate_return.weight)}><p>Leaving and coming back carries its own penalty. Doing it more than once carries a larger one.</p></Panel>
          <Panel n={4} title="Admire another city" fig="diversion" ok={w(c.diversion.weight)}><p>Landing somewhere else counts. Landing where you started counts for more.</p></Panel>
          <Panel n={5} title="Forget about sleep" fig="overnight" ok={w(c.overnight.weight)}><p>If a delay runs through the hours between midnight and five, those hours are counted. A red-eye that lands on time is not penalised. You knew.</p></Panel>
          <Panel n={6} title="Do not travel" fig="cancelled" ok={`Starts at ${Math.round(c.cancelled.base * 100)} points`}><p>Cancelled flights are scored separately. The record rarely says when you found out, so a plain cancellation is not a perfect 100. It rises if the aircraft had already left the gate, and with every minute it was out.</p></Panel>
        </ol>
        <div className="grid gap-12 py-16 md:grid-cols-2 lg:gap-20">
          <div><h2 className="text-5xl uppercase">What we do not do</h2>
            <ul className="mt-5 space-y-3 text-lg">{[
              'Count the same delay twice. Departure delay and the airline’s reasons are shown, but never scored on top of a late arrival.',
              'Guess. If a source did not record something, it contributes nothing, and the story leaves it out.',
              'Explain. The record says a flight came back to the gate. It does not say why, so neither do we.',
              'Joke about accidents. If a flight has no recorded landing, or its aircraft then stopped flying for days, we leave it out of the rankings. Most of those were probably only maintenance. We would rather miss the joke.',
              'Substitute. A missing day stays missing.'].map((t) => <li key={t} className="flex gap-3"><svg viewBox="0 0 20 20" className="mt-1.5 h-4 w-4 shrink-0" aria-hidden><path d="m3 3 14 14M17 3 3 17" stroke="#D94335" strokeWidth="5" /></svg><span>{t}</span></li>)}</ul></div>
          <div className="space-y-4 text-lg"><h2 className="text-5xl uppercase">Where it comes from</h2>
            <p>Airlines report every domestic flight to the US Department of Transportation: gate times, wheels up, wheels down, gate returns, diversions and cancellations. We score all of them, about 22,000 a day.</p>
            <p>That record is published about six weeks after each month ends. A free source that covers the whole country the next morning does not exist, so until it arrives the front page shows our estimates for the newest day we have, and says so.</p>
            <p>Rankings use the unrounded score. The highest daily winner so far reached {index1(Math.max(...site.dates.map((d) => d[5])))}.</p>
            <p><Link to="/report/demo" className="font-semibold underline underline-offset-4">Read the story of AS11</Link>, the flight that started this.</p></div>
        </div>
      </div>
    </div>
  )
}

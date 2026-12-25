import { Barcode } from './Barcode'
import { Link } from '../utils/router'

export function Footer() {
  return (
    <footer className="wrap grid gap-10 py-20 md:grid-cols-[22rem_1fr] md:gap-20">
      <div className="paper on-paper tag px-6 py-6">
        <p className="sign text-4xl uppercase">Claim check</p>
        <p className="mt-2 text-sm">Retain this portion. It will not help, but you will have it.</p>
        <Barcode seed="claimcheck" className="mt-5 h-12 w-full pr-6" />
        <p className="mt-2 font-mono text-xs">0 027 441108 LOST</p>
      </div>
      <div className="max-w-[62ch] space-y-4 self-end text-[.9375rem] text-dim">
        <p>Flight records come from the <a className="text-paper underline underline-offset-4" href="https://www.transtats.bts.gov/">US Bureau of Transportation Statistics</a>, which publishes each month about six weeks after it ends. Live airport conditions come from the <a className="text-paper underline underline-offset-4" href="https://nasstatus.faa.gov/">FAA</a>. Diverted flights are worked out from aircraft tracks by <a className="text-paper underline underline-offset-4" href="https://www.adsb.lol/">adsb.lol</a>, under the <a className="text-paper underline underline-offset-4" href="https://opendatacommons.org/licenses/odbl/1-0/">Open Database License</a>. Driving times use data © <a className="text-paper underline underline-offset-4" href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>.</p>
        <p>Flights whose outcome is not on record, or whose aircraft then went out of service, are left out of the rankings and the jokes. Not affiliated with any airline, airport or agency. <Link to="/how-it-works" className="text-paper underline underline-offset-4">How the index works</Link>.</p>
      </div>
    </footer>
  )
}

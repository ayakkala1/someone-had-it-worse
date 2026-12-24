import type { Site } from '../App'
import { Lookup } from '../components/Lookup'
import { useTitle } from '../hooks'
export function FindPage({ site }: { site: Site }) { useTitle('Find my flight | Someone Had It Worse'); return <Lookup meta={site.meta} heading="h1" /> }

import { useMemo, type CSSProperties } from 'react'
import { LivePaths } from '../components/hero/LivePaths'
import { analyse, type Clip } from '../lib/analysis'
import { useClip } from '../lib/clips'
import { useLang } from '../lib/i18n'
import './Hero.css'

const rise = (i: number) => ({ 'data-rise': '', style: { '--i': i } as CSSProperties })

function path(samples: Clip['tracks'][number]['samples']) {
  let d = '', last = -9
  for (const s of samples) {
    d += `${s.t - last < 1.2 ? 'L' : 'M'}${s.x} ${s.y}`
    last = s.t
  }
  return d
}

function AllPaths({ clip }: { clip: Clip }) {
  const lines = useMemo(() => clip.tracks.map((k) => path(k.samples)), [clip])
  return (
    <svg className="all-paths" viewBox={`0 0 ${clip.width} ${clip.height}`} preserveAspectRatio="xMaxYMin meet" aria-hidden="true">
      {lines.map((d, i) => <path key={i} d={d} />)}
    </svg>
  )
}

export function Hero() {
  const { t, num, pct } = useLang()
  const { clip } = useClip('supermarket')
  const a = useMemo(() => (clip ? analyse(clip) : null), [clip])
  const quiet = a?.zones.reduce((x, y) => (y.visitors < x.visitors ? y : x))

  return (
    <section className="hero board">
      <div className="tile hero-statement">
        <h1 {...rise(0)}>{t({ en: 'What shoppers do in your store', fr: 'Ce que font vos clients en rayon' })}</h1>
        <div className="hero-act">
          <p className="lead" {...rise(1)}>{t({
            en: 'Space Retail turns video from one fixed camera into paths, shelf stops, heatmaps and advice.',
            fr: 'Space Retail transforme la vidéo d’une caméra fixe en trajets, arrêts en rayon, cartes de chaleur et conseils.',
          })}</p>
          <div className="hero-actions" {...rise(2)}>
            <a className="button" href="#demo">{t({ en: 'Try the demo', fr: 'Essayer la démo' })}</a>
            <a className="link" href="#how">{t({ en: 'See how it works', fr: 'Voir le fonctionnement' })}</a>
          </div>
        </div>
      </div>

      <div className="tile media shutter hero-video"><LivePaths clip={clip} /></div>

      <div className="tile on-dark hero-paths" {...rise(1)}>
        {clip && <AllPaths clip={clip} />}
        <p className="hero-number figures">{a ? num(a.people) : '\u00a0'}</p>
        <p>{t({ en: 'paths recorded in three minutes of video', fr: 'trajets relevés en trois minutes de vidéo' })}</p>
        <p className="small muted">{t({ en: 'Computer-generated store by NVIDIA', fr: 'Magasin en images de synthèse, NVIDIA' })}</p>
      </div>

      <div className="tile hero-stop" {...rise(2)}>
        <p className="hero-number figures">{a ? pct(a.stopped / a.people) : '\u00a0'}</p>
        <p>{t({ en: 'stop at a shelf for three seconds or more', fr: 's’arrêtent à un rayon trois secondes ou plus' })}</p>
      </div>

      <a className="tile on-blue hero-quiet" href="#demo" {...rise(3)}>
        <p className="hero-number figures">{a && quiet
          ? t({ en: `${quiet.visitors} of ${a.people}`, fr: `${quiet.visitors} sur ${a.people}` }) : '\u00a0'}</p>
        <p>{quiet && t({
          en: `go near ${quiet.zone.name.en}. Find it in the demo`,
          fr: `passent au ${quiet.zone.name.fr.toLowerCase()}. À voir dans la démo`,
        })}</p>
      </a>
    </section>
  )
}

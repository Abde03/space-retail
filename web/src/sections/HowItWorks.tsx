import { useMemo, type CSSProperties, type ReactNode } from 'react'
import { analyse, type Clip } from '../lib/analysis'
import { asset, useClip } from '../lib/clips'
import { useLang } from '../lib/i18n'
import { sampleAt } from '../lib/paint'
import './HowItWorks.css'

const SHOPPER = 2, SHELF = 'z2'
// Moments and areas of the four stills, in clip seconds and pixels.
const CLOSE = '290 130 740 740', WHOLE_SHELF = '0 90 780 780'
const FOUND = 3.2, FOLLOWED = 9.6, STOPPED = 14

export function HowItWorks() {
  const { t, num } = useLang()
  const { clip } = useClip('supermarket')
  const facts = useMemo(() => (clip ? read(clip) : null), [clip])
  const seconds = facts ? num(facts.dwell) : ''

  const found = { en: 'Found by the detector', fr: 'Repéré par le détecteur' }
  const followed = { en: 'Followed across the floor', fr: 'Suivi dans le magasin' }
  const stopped = { en: `Stopped ${seconds} s at Shelf 2`, fr: `Arrêté ${seconds} s au rayon 2` }
  const counted = {
    en: `One of ${facts?.stoppers ?? ''} who stop there`, fr: `L’un des ${facts?.stoppers ?? ''} qui s’y arrêtent`,
  }
  const stages = [
    {
      tone: '', image: 'how-found', area: CLOSE, lines: [found],
      clause: { en: 'First, each person is found.', fr: 'D’abord, on repère chacun.' },
      detail: {
        en: 'YOLO11n looks at about eight images per second and marks everyone in view.',
        fr: 'YOLO11n examine environ huit images par seconde et repère chaque personne visible.',
      },
      drawing: facts && <Person {...facts.found} />,
    },
    {
      tone: 'mid', image: 'how-followed', area: CLOSE, lines: [found, followed],
      clause: { en: 'Then they are followed.', fr: 'Ensuite, on le suit.' },
      detail: {
        en: 'ByteTrack links the images. Clothing colour helps it find someone who was hidden for a while.',
        fr: 'ByteTrack relie les images. La couleur des vêtements aide à retrouver une personne un moment cachée.',
      },
      drawing: facts && <><Path d={facts.path} /><Person {...facts.followed} /></>,
    },
    {
      tone: 'on-blue', image: 'how-stopped', area: CLOSE, lines: [found, followed, stopped],
      clause: { en: 'Next, stops are timed.', fr: 'Puis on mesure ses arrêts.' },
      detail: {
        en: 'You mark the floor in front of each shelf. Three seconds inside that zone counts as a stop.',
        fr: 'Vous délimitez le sol devant chaque rayon. Trois secondes dans cette zone comptent comme un arrêt.',
      },
      drawing: facts && <><polygon className="how-zone" points={facts.zone} /><Path d={facts.path} /><Person {...facts.stopped} /></>,
    },
    {
      tone: 'on-dark', image: 'how-counted', area: WHOLE_SHELF, lines: [found, followed, stopped, counted],
      clause: { en: 'Last, everyone is added up.', fr: 'Enfin, on additionne tout.' },
      detail: {
        en: 'Plain rules compare the shelves and give advice, always with the figures behind it.',
        fr: 'Des règles simples comparent les rayons et donnent des conseils, toujours avec les chiffres.',
      },
      drawing: facts && <><polygon className="how-zone" points={facts.zone} />
        {facts.others.map((d, i) => <path key={i} className="how-other" d={d} />)}</>,
    },
  ]

  return (
    <section className="section how" id="how" aria-labelledby="how-title">
      <div className="how-top">
        <h2 id="how-title" data-rise>{t({ en: 'One shopper, start to finish', fr: 'Un client, de A à Z' })}</h2>
        <p className="lead" data-rise style={{ '--i': 1 } as CSSProperties}>{t({
          en: 'It all runs on an ordinary PC, without a graphics card. The video stays on that computer.',
          fr: 'Tout fonctionne sur un PC ordinaire, sans carte graphique. La vidéo reste sur cet ordinateur.',
        })}</p>
      </div>
      <ol className="how-strip">
        {stages.map((s, i) => (
          <li key={s.image} className={`how-field ${s.tone}`}>
            <div className="how-card" data-ui data-rise style={{ '--i': i } as CSSProperties}>
              <div className="how-still">
                <img src={asset(`media/${s.image}.jpg`)} alt="" width="467" height="467" loading="lazy" />
                <svg viewBox={s.area} aria-hidden="true">{s.drawing}</svg>
              </div>
              <div className="how-facts">
                <p className="how-who">{t({ en: 'Shopper 2', fr: 'Client 2' })}</p>
                <ul>{s.lines.map((l) => <li key={l.en}>{t(l)}</li>)}</ul>
              </div>
            </div>
            <div className="how-words" data-rise style={{ '--i': i + 1 } as CSSProperties}>
              <h3>{t(s.clause)}</h3>
              <p>{t(s.detail)}</p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  )
}

type Box = { x: number; y: number; width: number; height: number }

function Person(box: Box): ReactNode {
  return <><rect className="how-box" {...box} />
    <circle className="how-foot" cx={box.x + box.width / 2} cy={box.y + box.height} r="13" /></>
}

function Path({ d }: { d: string }) {
  return <><path className="how-path-edge" d={d} /><path className="how-path" d={d} /></>
}

/** Everything the four cards show about this shopper, read from the clip. */
function read(clip: Clip) {
  const a = analyse(clip)
  const samples = clip.tracks.find((k) => k.id === SHOPPER)!.samples
  const line = (s: typeof samples) => s.map((p, i) => `${i ? 'L' : 'M'}${p.x} ${p.y}`).join('')
  const box = (t: number): Box => {
    const s = sampleAt(samples, t)!
    return { x: s.x1, y: s.y1, width: s.x2 - s.x1, height: s.y - s.y1 }
  }
  const stops = a.stops.filter((v) => v.zone === SHELF)
  const zone = clip.zones.find((z) => z.id === SHELF)!
  return {
    found: box(FOUND), followed: box(FOLLOWED), stopped: box(STOPPED),
    path: line(samples.filter((s) => s.t <= FOLLOWED + 0.05)),
    dwell: stops.find((v) => v.track === SHOPPER)!.dwell,
    stoppers: a.zones.find((z) => z.zone.id === SHELF)!.stoppers,
    zone: zone.polygon.map(([x, y]) => `${x * clip.width},${y * clip.height}`).join(' '),
    others: stops.map((v) => line(clip.tracks.find((k) => k.id === v.track)!.samples
      .filter((s) => s.t >= v.start && s.t < v.end))),
  }
}

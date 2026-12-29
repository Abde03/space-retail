import { useId } from 'react'
import type { Analysis } from '../../lib/analysis'
import { useLang } from '../../lib/i18n'
import { STOPPING, TRAFFIC, type Step } from './text'

type Props = {
  step: Step; analysis: Analysis; inView: number
  stopS: number; onStopS: (s: number) => void
  onFocus: (zone: string | null) => void
  mine: string; kind: 'shelf' | 'staff'; onKind: (k: 'shelf' | 'staff') => void; onReset: () => void
  /** Shown instead of advice when there are too few people or shelves to compare. */
  tooFew?: string
}

function Threshold({ stopS, onStopS }: Pick<Props, 'stopS' | 'onStopS'>) {
  const { t } = useLang()
  const id = useId()
  return (
    <div className="threshold">
      <label htmlFor={id}>{t({ en: 'A stop lasts at least', fr: 'Un arrêt dure au moins' })} <b className="figures">{stopS} s</b></label>
      <input id={id} type="range" min={1} max={10} step={1} value={stopS} aria-valuetext={`${stopS} s`}
        onChange={(e) => onStopS(Number(e.target.value))} />
    </div>
  )
}

export function Panel(props: Props) {
  const { step, analysis: a, inView, onFocus, mine, kind } = props
  const { t, num, pct, lang } = useLang()
  const seconds = (s: number) => (s ? `${num(s, 1)} s` : t({ en: 'none', fr: 'aucun' }))
  const people = (n: number) => lang === 'fr' ? `${n} personne${n > 1 ? 's' : ''}` : `${n} ${n === 1 ? 'person' : 'people'}`

  if (step === 'watch') return (
    <dl className="numbers">
      <div><dt>{t({ en: 'In view right now', fr: 'À l’image en ce moment' })}</dt><dd>{num(inView)}</dd></div>
    </dl>
  )
  if (step === 'paths') return (
    <dl className="numbers">
      <div><dt>{t({ en: 'Paths in the whole video', fr: 'Parcours sur toute la vidéo' })}</dt><dd>{num(a.people)}</dd></div>
    </dl>
  )
  if (step === 'heatmap') return (
    <div className="scale" role="img" aria-label={t({ en: 'Light blue: little time. Dark blue: a lot of time.', fr: 'Bleu clair : peu de temps. Bleu foncé : beaucoup de temps.' })}>
      <span>{t({ en: 'Little time', fr: 'Peu de temps' })}</span><i /><i /><i /><i /><i /><span>{t({ en: 'A lot', fr: 'Beaucoup' })}</span>
    </div>
  )
  if (step === 'shelves') return (
    <>
      <table>
        <caption className="visually-hidden">{t({ en: 'Visitors and stops per shelf', fr: 'Visiteurs et arrêts par rayon' })}</caption>
        <thead><tr>
          <th scope="col">{t({ en: 'Shelf', fr: 'Rayon' })}</th>
          <th scope="col">{t({ en: 'Visitors', fr: 'Visiteurs' })}</th>
          <th scope="col">{t({ en: 'Who stop', fr: 'S’arrêtent' })}</th>
          <th scope="col">{t({ en: 'Typical stop', fr: 'Arrêt type' })}</th>
        </tr></thead>
        <tbody>{a.zones.map((z) => (
          <tr key={z.zone.id} onPointerEnter={() => onFocus(z.zone.id)} onPointerLeave={() => onFocus(null)}>
            <th scope="row">{t(z.zone.name)}</th>
            <td>{num(z.visitors)}</td><td>{num(z.stoppers)}</td><td>{seconds(z.medianStop)}</td>
          </tr>
        ))}</tbody>
      </table>
      <p className="small">{lang === 'fr'
        ? `Sur ${a.people} parcours, ${a.visited} passent par un rayon et ${a.stopped} s’y arrêtent.`
        : `Of ${a.people} paths, ${a.visited} go by a shelf and ${a.stopped} stop at one.`}</p>
      <Threshold {...props} />
    </>
  )
  if (step === 'advice') {
    if (!a.profiles) return (
      <p className="finding">{props.tooFew ?? (lang === 'fr'
        ? `Aucun conseil ici : ${people(a.people)}, c’est trop peu pour comparer des rayons. Le logiciel le dit au lieu de deviner. Le supermarché, lui, a assez de monde.`
        : `No advice here: ${people(a.people)} is too few to compare shelves. The software says so instead of guessing. The supermarket has enough shoppers.`)}</p>
    )
    return (
      <>
        {a.insights.map((i) => (
          <div className="finding" key={i.kind + i.zone.id}>
            {i.kind === 'cold' ? <>
              <p><b>{t(i.zone.name)}{t({ en: ' is a cold spot.', fr: ' est une zone froide.' })}</b> {lang === 'fr'
                ? `${i.visitors} parcours sur ${a.people} y passent, contre ${num(i.median)} pour le rayon médian.`
                : `${i.visitors} of ${a.people} paths go there, against ${num(i.median)} for the median shelf.`}</p>
              <p>{t({ en: 'Try clearer signs towards it, or place a product there that people come for.', fr: 'Améliorez la signalétique, ou placez-y un produit qui attire.' })}</p>
            </> : <>
              <p><b>{t(i.zone.name)}{t({ en: ': people pass, few stop.', fr: ' : du passage, peu d’arrêts.' })}</b> {lang === 'fr'
                ? `${pct(i.stopRate)} des ${i.visitors} visiteurs s’arrêtent (médiane : ${pct(i.median)}).`
                : `${pct(i.stopRate)} of ${i.visitors} visitors stop (median: ${pct(i.median)}).`}</p>
              <p>{t({ en: 'Try a display at the end of the aisle.', fr: 'Testez une tête de gondole visible depuis l’allée.' })}</p>
            </>}
          </div>
        ))}
        <table>
          <caption className="visually-hidden">{t({ en: 'Profile of each shelf', fr: 'Profil de chaque rayon' })}</caption>
          <thead><tr><th scope="col">{t({ en: 'Shelf', fr: 'Rayon' })}</th><th scope="col">{t({ en: 'Compared with the others', fr: 'Par rapport aux autres' })}</th></tr></thead>
          <tbody>{a.zones.map((z, i) => {
            const p = a.profiles![i]
            return (
              <tr key={z.zone.id} onPointerEnter={() => onFocus(z.zone.id)} onPointerLeave={() => onFocus(null)}>
                <th scope="row">{t(z.zone.name)}</th>
                <td>{t(TRAFFIC[p.traffic])}, {t(STOPPING[p.stops ?? 'unknown'])}</td>
              </tr>
            )
          })}</tbody>
        </table>
        <p className="small">{t({ en: 'These are leads to check in the store, not proven causes.', fr: 'Ce sont des pistes à vérifier en magasin, pas des causes prouvées.' })}</p>
      </>
    )
  }

  const own = a.zones.find((z) => z.zone.id === mine)
  return (
    <>
      <div className="kinds" role="group" aria-label={t({ en: 'Type of zone', fr: 'Type de zone' })}>
        <button type="button" aria-pressed={kind === 'shelf'} onClick={() => props.onKind('shelf')}>{t({ en: 'Shelf', fr: 'Rayon' })}</button>
        <button type="button" aria-pressed={kind === 'staff'} onClick={() => props.onKind('staff')}>{t({ en: 'Staff area', fr: 'Personnel' })}</button>
      </div>
      <dl className="numbers">{own ? <>
        <div><dt>{t({ en: 'Visitors', fr: 'Visiteurs' })}</dt><dd>{num(own.visitors)}</dd></div>
        <div><dt>{t({ en: 'Share of everyone', fr: 'Part du total' })}</dt><dd>{pct(own.visitShare)}</dd></div>
        <div><dt>{t({ en: 'Who stop', fr: 'S’arrêtent' })}</dt><dd>{num(own.stoppers)}</dd></div>
        <div><dt>{t({ en: 'Typical stop', fr: 'Arrêt type' })}</dt><dd>{seconds(own.medianStop)}</dd></div>
      </> : <>
        <div><dt>{t({ en: 'Left out as staff', fr: 'Exclus (personnel)' })}</dt><dd>{num(a.staff)}</dd></div>
        <div><dt>{t({ en: 'Still counted', fr: 'Encore comptés' })}</dt><dd>{num(a.people)}</dd></div>
      </>}</dl>
      {kind === 'staff' && <p className="small">{t({
        en: 'Whoever spends at least half their time in this area is left out of every figure.',
        fr: 'Toute personne qui y passe au moins la moitié de son temps est exclue de tous les chiffres.',
      })}</p>}
      <Threshold {...props} />
      <button type="button" className="reset" onClick={props.onReset}>{t({ en: 'Put the zone back', fr: 'Remettre la zone au départ' })}</button>
    </>
  )
}

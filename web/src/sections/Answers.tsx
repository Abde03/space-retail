import { useMemo, useState } from 'react'
import { analyse, occupancy, type Clip, type Text } from '../lib/analysis'
import { useClip } from '../lib/clips'
import { useLang } from '../lib/i18n'
import { Bars, type Bar } from '../components/proof/Bars'
import './Answers.css'

type Row = { id: string; question: Text; answer: string; how: Text; act: Text; chart?: { title: Text; bars: Bar[] } }
const SLICE_S = 20
const ENOUGH = 10 // people who stopped, below which a typical time means little

function useRows(clip: Clip | null): Row[] {
  const { t, num } = useLang()
  return useMemo(() => {
    if (!clip) return []
    const a = analyse(clip)
    const name = (i: number) => t(a.zones[i].zone.name)
    const missed = a.zones.reduce((m, z) => (z.visitors < m.visitors ? z : m))
    const most = a.zones.reduce((m, z) => (z.stoppers > m.stoppers ? z : m))
    const timed = a.zones.filter((z) => z.stoppers >= ENOUGH)
    const longest = timed.reduce((m, z) => (z.medianStop > m.medianStop ? z : m), timed[0])
    const seconds = (v: number) => `${num(v, 1)} s`
    let from = 0, to = 0
    a.transitions.forEach((line, i) => line.forEach((n, j) => { if (n > a.transitions[from][to]) { from = i; to = j } }))
    const moves = a.transitions.flatMap((line, i) => line.map((n, j) => ({ i, j, n })))
      .filter((m) => m.n > 0).sort((x, y) => y.n - x.n)
    const crowd = occupancy(clip, Math.round(clip.duration / SLICE_S))
    const peak = crowd.indexOf(Math.max(...crowd))
    const clock = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
    const of = (n: number, total: number) => t({ en: `${n} of ${total}`, fr: `${n} sur ${total}` })
    return [
      {
        id: 'missed',
        question: { en: 'Which shelf do people miss?', fr: 'Quel rayon passe inaperçu ?' },
        answer: `${t(missed.zone.name)}, ${of(missed.visitors, a.people)}`,
        how: {
          en: `We count each path that enters the floor area in front of a shelf. Only ${missed.visitors} of the ${a.people} paths reached this one.`,
          fr: `On compte chaque trajectoire qui entre sur le sol devant un rayon. Seules ${missed.visitors} des ${a.people} trajectoires sont passées ici.`,
        },
        act: {
          en: 'Point to it with a sign, or move a popular product there. Then film again and compare.',
          fr: "Signalez-le mieux, ou placez-y un produit d'appel. Puis filmez à nouveau et comparez.",
        },
        chart: {
          title: { en: 'Visitors per shelf', fr: 'Visiteurs par rayon' },
          bars: a.zones.map((z) => ({ label: t(z.zone.name), value: z.visitors, text: num(z.visitors), tone: z === missed ? 'strong' as const : undefined })),
        },
      },
      {
        id: 'stops',
        question: { en: 'Where do they stop most?', fr: "Où s'arrête-t-on le plus ?" },
        answer: `${t(most.zone.name)}, ${of(most.stoppers, most.visitors)}`,
        how: {
          en: 'A stop means staying at least 3 seconds in front of the shelf. Walking past does not count.',
          fr: "Un arrêt, c'est rester au moins 3 secondes devant le rayon. Passer devant ne compte pas.",
        },
        act: {
          en: 'Use this spot for what you want seen: a new product, a better margin, a promotion.',
          fr: 'Réservez cet endroit à ce que vous voulez montrer : nouveauté, meilleure marge, promotion.',
        },
        chart: {
          title: { en: 'Visitors who stop', fr: "Visiteurs qui s'arrêtent" },
          bars: a.zones.map((z) => ({ label: t(z.zone.name), value: z.stoppers, text: of(z.stoppers, z.visitors), tone: z === most ? 'strong' as const : undefined })),
        },
      },
      {
        id: 'time',
        question: { en: 'How long do they stay?', fr: 'Combien de temps restent-ils ?' },
        answer: timed.length
          ? `${t(longest.zone.name)}, ${seconds(longest.medianStop)}`
          : t({ en: 'Too few stops to say', fr: "Trop peu d'arrêts" }),
        how: {
          en: `This is the middle stop: half are shorter, half are longer. The headline is the longest one among shelves where at least ${ENOUGH} people stopped.`,
          fr: `C'est l'arrêt du milieu : la moitié sont plus courts, l'autre moitié plus longs. Le chiffre affiché est le plus long, parmi les rayons où au moins ${ENOUGH} personnes se sont arrêtées.`,
        },
        act: {
          en: 'A long stop can mean interest or confusion. Go and look: are the prices easy to read?',
          fr: "Un long arrêt peut dire intérêt ou hésitation. Allez voir : les prix sont-ils faciles à lire ?",
        },
        chart: {
          title: { en: 'Typical stop, and how many people stopped', fr: 'Arrêt typique, et nombre de personnes arrêtées' },
          bars: a.zones.map((z) => ({ label: t(z.zone.name), value: z.medianStop, text: `${seconds(z.medianStop)} (${z.stoppers})`, tone: z.stoppers >= ENOUGH ? 'strong' as const : undefined })),
        },
      },
      {
        id: 'next',
        question: { en: 'Where do they go next?', fr: 'Où vont-ils ensuite ?' },
        answer: t({
          en: `${name(from)} to ${name(to)}, ${a.transitions[from][to]} times`,
          fr: `${name(from)} puis ${name(to)}, ${a.transitions[from][to]} fois`,
        }),
        how: {
          en: 'We read the stops along each path in order, and count every move from one shelf to the next.',
          fr: "On lit les arrêts de chaque trajectoire dans l'ordre, et on compte chaque passage d'un rayon au suivant.",
        },
        act: {
          en: 'Put products that go together along this route. With this few moves, treat it as a hint.',
          fr: 'Placez sur ce trajet des produits qui vont ensemble. Avec si peu de passages, ce n’est qu’un indice.',
        },
        chart: {
          title: { en: 'Moves between two shelves', fr: "Passages d'un rayon à l'autre" },
          bars: moves.map((m, k) => ({
            label: `${name(m.i)} → ${name(m.j).replace(/\D+/, '')}`, value: m.n, text: num(m.n), tone: k === 0 ? 'strong' as const : undefined,
          })),
        },
      },
      {
        id: 'busy',
        question: { en: 'When is it busiest?', fr: "Quand y a-t-il le plus de monde ?" },
        answer: t({
          en: `${clock(peak * SLICE_S)} to ${clock((peak + 1) * SLICE_S)}, ${num(crowd[peak])} people`,
          fr: `${clock(peak * SLICE_S)} à ${clock((peak + 1) * SLICE_S)}, ${num(crowd[peak])} personnes`,
        }),
        how: {
          en: `We average how many people are in view in each ${SLICE_S}-second slice. This clip lasts only 3 minutes.`,
          fr: `On calcule le nombre moyen de personnes visibles par tranche de ${SLICE_S} secondes. Cet extrait ne dure que 3 minutes.`,
        },
        act: {
          en: 'On a full day of video, the same count shows when to open a second till.',
          fr: 'Sur une journée entière, le même calcul montre quand ouvrir une deuxième caisse.',
        },
        chart: {
          title: { en: 'People in view, on average', fr: 'Personnes visibles, en moyenne' },
          bars: crowd.map((v, i) => ({ label: clock(i * SLICE_S), value: v, text: num(v, 1), tone: i === peak ? 'strong' as const : undefined })),
        },
      },
      {
        id: 'staff',
        question: { en: 'Who is left out?', fr: "Qui n'est pas compté ?" },
        answer: a.staff ? t({ en: `${a.staff} staff`, fr: `${a.staff} employés` }) : t({ en: 'Staff, once marked', fr: 'Le personnel, si indiqué' }),
        how: {
          en: 'Draw a staff area, for example behind the till. Anyone who spends at least half their time in it is left out of every figure. No area is marked in this clip, so everyone counts.',
          fr: 'Dessinez une zone du personnel, par exemple derrière la caisse. Qui y passe au moins la moitié de son temps est exclu de tous les chiffres. Aucune zone n’est marquée dans cet extrait : tout le monde compte.',
        },
        act: {
          en: 'Employees who walk the aisles still count as customers, because only position matters.',
          fr: 'Un employé qui circule dans les rayons reste compté comme client, car seule la position compte.',
        },
      },
    ]
  }, [clip, t, num])
}

export function Answers() {
  const { t } = useLang()
  const { clip, failed } = useClip('supermarket')
  const rows = useRows(clip)
  const [open, setOpen] = useState('missed')
  return (
    <section id="answers" className="section answers" aria-labelledby="answers-title">
      <div className="intro">
        <h2 id="answers-title" data-rise>{t({ en: 'What the video tells you', fr: 'Ce que dit la vidéo' })}</h2>
        <p className="lead" data-rise style={{ '--i': 1 } as React.CSSProperties}>
          {t({
            en: 'Six questions a shop manager asks, answered from the 3-minute supermarket clip in the demo.',
            fr: "Six questions de responsable de magasin, avec les réponses tirées de l'extrait de 3 minutes de la démo.",
          })}
        </p>
      </div>
      <div className="rows on-dark">
        {!clip && <p className="loading" role="status">{failed
          ? t({ en: 'The results could not be loaded. Reload the page to try again.', fr: "Les résultats n'ont pas pu être chargés. Rechargez la page pour réessayer." })
          : t({ en: 'Loading the results…', fr: 'Chargement des résultats…' })}</p>}
        {rows.map((r, i) => {
          const isOpen = r.id === open
          return (
            <div key={r.id} className={isOpen ? 'row open' : 'row'} data-rise style={{ '--i': i } as React.CSSProperties}>
              <h3>
                <button aria-expanded={isOpen} aria-controls={`answer-${r.id}`} onClick={() => setOpen(isOpen ? '' : r.id)}>
                  <span>{t(r.question)}</span>
                  <span className="answer figures">{r.answer}</span>
                  <span className="sign" aria-hidden="true" />
                </button>
              </h3>
              <div className="panel" id={`answer-${r.id}`} hidden={!isOpen}>
                <div className="words"><p>{t(r.how)}</p><p>{t(r.act)}</p></div>
                {r.chart && <Bars title={t(r.chart.title)} bars={r.chart.bars} />}
              </div>
            </div>
          )
        })}
      </div>
    </section>
  )
}

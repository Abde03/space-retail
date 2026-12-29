import type { CSSProperties } from 'react'
import { useLang } from '../lib/i18n'
import { Bars } from '../components/proof/Bars'
import tableware from '../components/proof/tableware.jpg'
import './Accuracy.css'

// Every figure comes from docs/measurements.md: supermarket clip, minutes 7 to 10, resolution 960.
const rise = (i: number) => ({ 'data-rise': true, style: { '--i': i } as CSSProperties })

export function Accuracy() {
  const { t, pct, num } = useLang()
  const marks = [
    {
      big: pct(0.63),
      title: t({ en: 'People keep their number', fr: 'Chacun garde son numéro' }),
      text: t({
        en: `Score for following each person without mixing them up (IDF1), out of ${pct(1)}. It was ${pct(0.37)} before.`,
        fr: `Note du suivi de chaque personne sans confusion (IDF1), sur ${pct(1)}. Elle était de ${pct(0.37)} avant.`,
      }),
    },
    {
      big: pct(0.57),
      title: t({ en: 'Stop at a shelf', fr: "S'arrêtent à un rayon" }),
      text: t({
        en: `The real share is ${pct(0.81)}, so this is still too low. It was ${pct(0.43)} before.`,
        fr: `La vraie part est de ${pct(0.81)} : c'est encore trop bas. C'était ${pct(0.43)} avant.`,
      }),
    },
    {
      big: num(9),
      title: t({ en: 'Paths that mix people up', fr: 'Trajectoires mélangées' }),
      text: t({ en: 'They join two or more people. There should be none. There were 20 before.', fr: "Elles réunissent plusieurs personnes. Il ne devrait y en avoir aucune. Il y en avait 20 avant." }),
    },
    {
      big: t({ en: '3 of 4', fr: '3 sur 4' }),
      title: t({ en: 'Shelves judged correctly', fr: 'Rayons bien jugés' }),
      text: t({
        en: 'Same verdict as with the real positions, such as "rarely visited". It was 1 of 4 before.',
        fr: "Même verdict qu'avec les vraies positions, par exemple « peu visité ». C'était 1 sur 4 avant.",
      }),
    },
  ]
  return (
    <section id="accuracy" className="section accuracy" aria-labelledby="accuracy-title">
      <div className="board">
        <div className="tile on-blue head" {...rise(0)}>
          <h2 id="accuracy-title">{t({ en: 'Checked against the truth', fr: 'Comparé à la vérité' })}</h2>
          <p className="lead">{t({
            en: 'In a virtual supermarket, the exact position of every person is known. We compared three minutes the tool had never been tuned on.',
            fr: "Dans un supermarché virtuel, on connaît la position exacte de chacun. On a comparé trois minutes qui n'ont pas servi au réglage.",
          })}</p>
        </div>
        <div className="tile count" {...rise(1)}>
          <h3>{t({ en: 'It still counts too many people', fr: 'Il compte encore trop de monde' })}</h3>
          <Bars title={t({ en: 'Paths counted in the same three minutes', fr: 'Trajectoires comptées sur les mêmes trois minutes' })} bars={[
            { label: t({ en: 'Before', fr: 'Avant' }), value: 82, text: '82', tone: 'before' },
            { label: t({ en: 'Now', fr: 'Maintenant' }), value: 42, text: '42', tone: 'now' },
            { label: t({ en: 'Real', fr: 'Réel' }), value: 32, text: '32', tone: 'real' },
          ]} />
          <p className="small">{t({
            en: '"Before" uses position alone. "Now" also compares clothing colours to recognise someone who was hidden.',
            fr: "« Avant » n'utilise que la position. « Maintenant » compare aussi la couleur des vêtements pour reconnaître une personne qui était cachée.",
          })}</p>
        </div>
        {marks.map((m, i) => (
          <div key={m.title} className="tile mark" {...rise(i)}>
            <p className="big figures">{m.big}</p><h3>{m.title}</h3><p>{m.text}</p>
          </div>
        ))}
        <div className="tile media photo" {...rise(0)}>
          <img src={tableware} width={720} height={404} loading="lazy" alt={t({
            en: 'Tableware aisle with four shoppers, the upper part of each one blurred',
            fr: 'Rayon vaisselle avec quatre clients, le haut de chaque silhouette flouté',
          })} />
        </div>
        <div className="tile mark real" {...rise(1)}>
          <p className="big figures">{t({ en: '6 of 6', fr: '6 sur 6' })}</p>
          <h3>{t({ en: 'Shoppers in a real shop clip', fr: 'Clients dans un vrai magasin' })}</h3>
          <p>{t({
            en: 'The tool was tuned on this same clip. It shows the method works here, not how accurate it is elsewhere.',
            fr: "L'outil a été réglé sur ce même extrait. Cela montre que la méthode marche ici, pas sa précision ailleurs.",
          })}</p>
        </div>
        <div className="tile mark real" {...rise(2)}>
          <p className="big figures">{t({ en: '12 of 25', fr: '12 sur 25' })}</p>
          <h3>{t({ en: 'Seconds of reaching found', fr: 'Secondes de bras tendu trouvées' })}</h3>
          <p>{t({
            en: 'About half are missed, mostly when the arm is hidden. There were no false alarms in 96 seconds without reaching.',
            fr: 'Environ la moitié est manquée, surtout quand le bras est caché. Aucune fausse alerte sur 96 secondes sans geste.',
          })}</p>
        </div>
        <div className="tile on-dark weak" {...rise(0)}>
          <h3>{t({ en: 'What is still weak', fr: 'Ce qui reste fragile' })}</h3>
          <ul>
            <li>{t({
              en: 'Totals are approximate. Use them to compare shelves, not as an exact number of customers.',
              fr: 'Les totaux sont approximatifs. Ils servent à comparer les rayons, pas à compter les clients exactement.',
            })}</li>
            <li>{t({
              en: 'Small or partly hidden people are often missed, and one person can be split into several paths.',
              fr: 'Les personnes petites ou en partie cachées sont souvent manquées, et une même personne peut être coupée en plusieurs trajectoires.',
            })}</li>
            <li>{t({
              en: 'Virtual shoppers walk without really shopping. This tests the following of people, not their behaviour.',
              fr: 'Les clients virtuels marchent sans vraiment faire leurs courses. On teste ici le suivi des personnes, pas leur comportement.',
            })}</li>
          </ul>
        </div>
      </div>
    </section>
  )
}

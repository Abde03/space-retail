import { useState } from 'react'
import type { Text } from '../lib/analysis'
import data from '../lib/comparison.json'
import { useLang } from '../lib/i18n'
import './Compare.css'

// Computed by scripts/export_web.py from the simulated store; tests/test_compare.py keeps it up to date.
type Row = (typeof data.changed)[number]
type Case = keyof typeof data
const REACH = 0.6 // the axis goes from -60 to +60 points
const at = (share: number) => `${((share + REACH) / (2 * REACH)) * 100}%`
const share = ([count, total]: number[]) => count / total
const isClear = (r: Row) => r.verdict === 'up' || r.verdict === 'down'

const CASES: { id: Case; label: Text }[] = [
  { id: 'changed', label: { en: 'Two things changed', fr: 'Deux changements' } },
  { id: 'same', label: { en: 'Nothing changed', fr: 'Rien n’a changé' } },
]
const STORY: Record<Case, Text> = {
  changed: {
    en: 'A sign now points to the toiletries, and the groceries have a display at the end of the aisle.',
    fr: 'Un panneau indique maintenant l’hygiène, et l’épicerie a une tête de gondole.',
  },
  same: {
    en: 'The same store on another day, with the same layout. People never do exactly the same thing twice.',
    fr: 'Le même magasin un autre jour, sans rien toucher. Les clients ne font jamais deux fois la même chose.',
  },
}
const CHARTS: { metric: string; title: Text }[] = [
  { metric: 'visits', title: { en: 'People who go there', fr: 'Clients qui y passent' } },
  { metric: 'stops', title: { en: 'Visitors who stop', fr: 'Visiteurs qui s’arrêtent' } },
]

export function Compare() {
  const { t, pct, num } = useLang()
  const [picked, setPicked] = useState<Case>('changed')
  const rows = data[picked]
  const clear = rows.filter(isClear)
  const signed = (v: number) => {
    const n = Math.round(v * 100)
    return n > 0 ? `+${num(n)}` : n < 0 ? `−${num(-n)}` : '0'
  }
  const sentence = (r: Row) => {
    const more = r.verdict === 'up'
    return r.metric === 'visits'
      ? t(more ? { en: 'more people go there', fr: 'plus de clients y passent' } : { en: 'fewer people go there', fr: 'moins de clients y passent' })
      : t(more ? { en: 'more visitors stop', fr: 'plus de visiteurs s’arrêtent' } : { en: 'fewer visitors stop', fr: 'moins de visiteurs s’arrêtent' })
  }
  return (
    <section id="compare" className="section compare" aria-labelledby="compare-title">
      <div className="intro">
        <h2 id="compare-title" data-rise>{t({ en: 'Did your change work?', fr: 'Votre changement a-t-il marché ?' })}</h2>
        <p className="lead" data-rise>{t({
          en: 'Move a shelf, film again, and the full app compares the two. It says when a difference is too small to be sure.',
          fr: 'Déplacez un rayon, filmez à nouveau, et l’application complète compare les deux. Elle dit quand un écart est trop petit pour être sûr.',
        })}</p>
      </div>
      <div className="board">
        <div className="tile on-dark verdict" data-rise>
          <div>
            <div className="cases" role="group" aria-label={t({ en: 'Between the two videos', fr: 'Entre les deux vidéos' })}>
              {CASES.map((c) => (
                <button key={c.id} type="button" aria-pressed={picked === c.id} onClick={() => setPicked(c.id)}>{t(c.label)}</button>
              ))}
            </div>
            <p className="story">{t(STORY[picked])}</p>
          </div>
          <div className="found" aria-live="polite">
            {clear.map((r) => (
              <div key={r.name.en + r.metric}>
                <h3>{t(r.name)}{t({ en: ': ', fr: '\u00a0: ' })}{sentence(r)}</h3>
                <p className="figures">{t({
                  en: `${pct(share(r.before))} before, ${pct(share(r.after))} after`,
                  fr: `${pct(share(r.before))} avant, ${pct(share(r.after))} après`,
                })}</p>
              </div>
            ))}
            {!clear.length && (
              <div>
                <h3>{t({ en: 'No clear change', fr: 'Aucun changement net' })}</h3>
                <p>{t({
                  en: 'Every difference is small enough to be chance, so the app does not announce any.',
                  fr: 'Chaque écart est assez petit pour être dû au hasard. L’application n’en annonce donc aucun.',
                })}</p>
              </div>
            )}
          </div>
        </div>
        {CHARTS.map((c) => (
          <div key={c.metric} className="tile" data-rise>
            <table>
              <caption>
                <h3>{t(c.title)}</h3>
                <span className="small muted">{t({ en: 'Difference in points, before to after', fr: 'Écart en points, entre avant et après' })}</span>
              </caption>
              <thead className="visually-hidden"><tr>
                <th scope="col">{t({ en: 'Shelf', fr: 'Rayon' })}</th>
                <th scope="col">{t({ en: 'Where the real difference could lie', fr: 'Où peut se trouver le vrai écart' })}</th>
                <th scope="col">{t({ en: 'Difference', fr: 'Écart' })}</th>
              </tr></thead>
              <tbody>{rows.filter((r) => r.metric === c.metric).map((r) => (
                <tr key={r.name.en} data-clear={isClear(r)}>
                  <th scope="row">{t(r.name)}</th>
                  <td>
                    <span className="visually-hidden">{t({
                      en: `${signed(r.low)} to ${signed(r.high)}`, fr: `de ${signed(r.low)} à ${signed(r.high)}`,
                    })}</span>
                    <span className="range" aria-hidden="true" title={`${pct(share(r.before))} → ${pct(share(r.after))}`}>
                      <i className="line" style={{ left: at(r.low), right: `calc(100% - ${at(r.high)})` }} />
                      <i className="dot" style={{ left: at(share(r.after) - share(r.before)) }} />
                    </span>
                  </td>
                  <td className="figures">{signed(share(r.after) - share(r.before))}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        ))}
      </div>
      <p className="small note">{t({
        en: 'Simulated store: these shoppers are invented. The dot is the difference measured, the line is where the real one could lie. When the line crosses the middle, chance alone could explain it. Blue marks a clear change.',
        fr: 'Magasin simulé\u00a0: ces clients sont inventés. Le point est l’écart mesuré, le trait montre où peut se trouver le vrai. Quand le trait croise le milieu, le hasard suffit à l’expliquer. En bleu, un changement net.',
      })}</p>
    </section>
  )
}

import { author } from '../../config'
import { asset } from '../../lib/clips'
import { useLang } from '../../lib/i18n'
import './ClosingAction.css'

export function ClosingAction() {
  const { t } = useLang()
  return (
    <div className="closing" data-rise>
      <div className="tile media">
        <img src={asset('media/tableware.jpg')} alt="" width="720" height="404" loading="lazy" />
      </div>
      <div className="tile on-blue">
        <h2>{t({ en: 'Follow the shoppers', fr: 'Suivez les clients' })}</h2>
        <p className="lead">{t({
          en: 'Play an analysed video, then draw your own shelf and watch the figures change.',
          fr: 'Lancez une vidéo analysée, puis dessinez votre propre rayon et regardez les chiffres changer.',
        })}</p>
        <div className="actions">
          <a className="button light" href="#demo">{t({ en: 'Try the demo', fr: 'Essayer la démo' })}</a>
          {author.github && <a className="link" href={author.github}>{t({ en: 'See the code', fr: 'Voir le code' })}</a>}
          {author.email && <a className="link" href={`mailto:${author.email}`}>{t({ en: 'Write to me', fr: 'M’écrire' })}</a>}
        </div>
      </div>
      <div className="tile on-dark" aria-hidden="true" />
    </div>
  )
}

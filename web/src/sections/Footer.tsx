import { author } from '../config'
import { useLang } from '../lib/i18n'
import './Footer.css'

const pages = [
  { href: '#demo', text: { en: 'Demo', fr: 'Démo' } },
  { href: '#live', text: { en: 'Try it live', fr: 'En direct' } },
  { href: '#how', text: { en: 'How it works', fr: 'Fonctionnement' } },
  { href: '#answers', text: { en: 'Results', fr: 'Résultats' } },
  { href: '#accuracy', text: { en: 'Accuracy', fr: 'Fiabilité' } },
  { href: '#own-video', text: { en: 'Full app', fr: 'Application' } },
  { href: '#questions', text: { en: 'Questions', fr: 'Questions' } },
]
// Block heights, as a share of the band.
const words: [string, number[]][] = [['Space', [100, 74, 88, 66, 94]], ['Retail', [82, 100, 70, 90, 62, 84]]]

export function Footer() {
  const { t } = useLang()
  const links = [
    { href: author.site, label: author.site.replace('https://', '') },
    { href: author.github, label: 'GitHub' },
    { href: author.linkedin, label: 'LinkedIn' },
    { href: author.email && `mailto:${author.email}`, label: author.email },
  ].filter((l) => l.href)
  return (
    <footer className="footer on-dark">
      <p className="visually-hidden">Space Retail</p>
      <div className="wordmark" aria-hidden="true" data-rise>
        {words.map(([word, heights]) => (
          <div key={word}>
            {[...word].map((letter, i) => <span key={i} style={{ height: `${heights[i]}%` }}>{letter}</span>)}
          </div>
        ))}
      </div>
      <div className="columns">
        <nav aria-label={t({ en: 'Footer', fr: 'Pied de page' })}>
          <ul>{pages.map((p) => <li key={p.href}><a href={p.href}>{t(p.text)}</a></li>)}</ul>
        </nav>
        <div>
          <h3>{t({ en: 'Built with', fr: 'Réalisé avec' })}</h3>
          <p>{t({
            en: 'YOLO11 and ByteTrack to detect and follow people, pandas for the figures, Streamlit for the app. React, TypeScript and Vite for this site, ONNX Runtime for the live analysis.',
            fr: 'YOLO11 et ByteTrack pour détecter et suivre les personnes, pandas pour les chiffres, Streamlit pour l’application. React, TypeScript et Vite pour ce site, ONNX Runtime pour l’analyse en direct.',
          })}</p>
        </div>
        <div className="credits">
          <h3>{t({ en: 'Video credits', fr: 'Crédits vidéo' })}</h3>
          <p>
            {t({ en: 'Supermarket: ', fr: 'Supermarché : ' })}
            <a className="link" href="https://huggingface.co/datasets/nvidia/PhysicalAI-SmartSpaces">PhysicalAI-SmartSpaces</a>
            {t({ en: ' by NVIDIA, ', fr: ', NVIDIA, ' })}<License />
            {t({ en: '. A computer-made scene, brightened, with paths and zones drawn on top.', fr: '. Scène de synthèse, éclaircie, avec trajectoires et zones ajoutées.' })}
          </p>
          <p>
            {t({ en: 'Tableware aisle: ', fr: 'Rayon vaisselle : ' })}
            <a className="link" href="https://github.com/intel-iot-devkit/sample-videos">sample-videos</a>
            {t({ en: ' by Intel IoT DevKit, ', fr: ', Intel IoT DevKit, ' })}<License />
            {t({ en: '. People blurred, with paths and zones drawn on top.', fr: '. Personnes floutées, avec trajectoires et zones ajoutées.' })}
          </p>
          <p>{t({ en: 'Typeface: IBM Plex Sans, SIL Open Font License.', fr: 'Police : IBM Plex Sans, licence SIL Open Font.' })}</p>
        </div>
        {(author.name || links.length > 0) && (
          <div>
            <h3>{author.name || t({ en: 'Contact', fr: 'Contact' })}</h3>
            <ul>{links.map((l) => <li key={l.label}><a href={l.href}>{l.label}</a></li>)}</ul>
          </div>
        )}
      </div>
    </footer>
  )
}

const License = () => <a className="link" href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>

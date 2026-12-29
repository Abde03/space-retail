import { useLang } from '../lib/i18n'
import './Header.css'

const links = [
  { href: '#live', text: { en: 'Try it live', fr: 'En direct' } },
  { href: '#how', text: { en: 'How it works', fr: 'Fonctionnement' } },
  { href: '#answers', text: { en: 'Results', fr: 'Résultats' } },
  { href: '#accuracy', text: { en: 'Accuracy', fr: 'Fiabilité' } },
  { href: '#own-video', text: { en: 'Full app', fr: 'Application' } },
  { href: '#questions', text: { en: 'Questions', fr: 'Questions' } },
]

export function Header() {
  const { t, lang, setLang } = useLang()
  return (
    <header className="header">
      <a className="name" href="#main">
        <svg viewBox="0 0 32 32" aria-hidden="true">
          <path fill="var(--blue)" d="M0 0h32v32H0z" />
          <path fill="none" stroke="#fff" strokeWidth="4" d="M7 25V15h10V7h8" />
          <path fill="#fff" d="M21 3h8v8h-8z" />
        </svg>
        Space Retail
      </a>
      <nav aria-label={t({ en: 'Page', fr: 'Page' })}>
        {links.map((l) => <a key={l.href} href={l.href}>{t(l.text)}</a>)}
      </nav>
      <div className="lang" role="group" aria-label={t({ en: 'Language', fr: 'Langue' })}>
        <button aria-pressed={lang === 'en'} aria-label="English" onClick={() => setLang('en')}>EN</button>
        <button aria-pressed={lang === 'fr'} aria-label="Français" onClick={() => setLang('fr')}>FR</button>
      </div>
      <a className="try" href="#demo">{t({ en: 'Try the demo', fr: 'Essayer la démo' })}</a>
    </header>
  )
}

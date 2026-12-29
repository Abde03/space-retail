import { Header } from './sections/Header'
import { Hero } from './sections/Hero'
import { Demo } from './sections/Demo'
import { Live } from './sections/Live'
import { HowItWorks } from './sections/HowItWorks'
import { Answers } from './sections/Answers'
import { Compare } from './sections/Compare'
import { Accuracy } from './sections/Accuracy'
import { OwnVideo } from './sections/OwnVideo'
import { Questions } from './sections/Questions'
import { Footer } from './sections/Footer'
import { useLang } from './lib/i18n'
import { useReveal } from './lib/reveal'

const sections = { Hero, Demo, Live, HowItWorks, Answers, Compare, Accuracy, OwnVideo, Questions }
// During development, ?only=Demo,Hero shows just those sections.
const only = import.meta.env.DEV ? new URLSearchParams(location.search).get('only')?.split(',') : undefined

export function App() {
  const { t } = useLang()
  useReveal()
  return (
    <>
      <a className="skip" href="#main">{t({ en: 'Skip to content', fr: 'Aller au contenu' })}</a>
      <Header />
      <main id="main">
        {Object.entries(sections).map(([name, Section]) =>
          (!only || only.includes(name)) && <Section key={name} />)}
      </main>
      <Footer />
    </>
  )
}

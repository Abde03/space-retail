import { useState } from 'react'
import { author } from '../config'
import { asset } from '../lib/clips'
import { useLang } from '../lib/i18n'
import './OwnVideo.css'

const commands = [
  'py -3.11 -m venv $HOME\\.venvs\\space-retail',
  '& $HOME\\.venvs\\space-retail\\Scripts\\python.exe -m pip install -r requirements.txt',
  '& $HOME\\.venvs\\space-retail\\Scripts\\python.exe -m streamlit run app.py',
]

const copy = {
  title: { en: 'Use the full app', fr: 'Utilisez l’application complète' },
  lead: {
    en: 'The live version above looks at 30 seconds. The app handles whole videos, sees distant people better, notices reaching arms, keeps your analyses and compares two of them. It runs on your computer too.',
    fr: 'La version en direct ci-dessus se limite à 30 secondes. L’application traite des vidéos entières, voit mieux les personnes éloignées, repère les bras tendus, garde vos analyses et en compare deux. Elle aussi tourne sur votre ordinateur.',
  },
  choose: { en: 'Choose a video', fr: 'Choisissez une vidéo' },
  chooseText: {
    en: 'One camera that does not move, placed high enough to see the floor and people’s feet.',
    fr: 'Une seule caméra, immobile, placée assez haut pour voir le sol et les pieds des clients.',
  },
  mark: { en: 'Mark the shelves', fr: 'Repérez les rayons' },
  markText: {
    en: 'The app finds the shelves and draws a zone on the floor in front of each. You accept, correct or refuse them one by one, then add the tills and the entrance. A staff zone keeps employees out of the figures.',
    fr: 'L’application repère les rayons et dessine une zone au sol devant chacun. Vous les acceptez, corrigez ou refusez un par un, puis ajoutez les caisses et l’entrée. Une zone « Personnel » exclut les employés des chiffres.',
  },
  run: { en: 'Run the analysis', fr: 'Lancez l’analyse' },
  minutes: { en: '3 minutes', fr: '3 minutes' },
  runText: {
    en: 'That is what a clip of 65 seconds took on a laptop without a graphics card. More shoppers take longer.',
    fr: 'C’est le temps mesuré pour un extrait de 65 secondes sur un portable sans carte graphique. Plus il y a de clients, plus c’est long.',
  },
  read: { en: 'Read the dashboard', fr: 'Lisez le tableau de bord' },
  readText: {
    en: 'See where people spend time, which shelves make them stop, where they go next, and what to test first.',
    fr: 'Voyez où les clients passent du temps, quels rayons les arrêtent, où ils vont ensuite et quoi tester en premier.',
  },
  altRaw: { en: 'A supermarket seen from a camera above the tills', fr: 'Un supermarché vu d’une caméra placée au-dessus des caisses' },
  altZones: { en: 'The app’s zone editor: four shelf zones outlined in blue on the shop floor', fr: 'L’éditeur de zones : quatre rayons entourés de bleu sur le sol du magasin' },
  altHeat: { en: 'The app’s dashboard: 40 paths, 70% stop at a shelf, and a heatmap of the shop floor', fr: 'Le tableau de bord : 40 trajectoires, 70 % s’arrêtent à un rayon, et la carte de chaleur du magasin' },
  caption: {
    en: 'Zones and dashboard as the app shows them, for the supermarket clip.',
    fr: 'Zones et tableau de bord tels que l’application les affiche, pour l’extrait du supermarché. Elle s’ouvre en anglais ; le français se choisit dans la barre latérale.',
  },
  install: { en: 'Install and start', fr: 'Installer et lancer' },
  installText: {
    en: 'You need Windows and Python 3.11, and about 2.5 GB of free space. No graphics card. Open PowerShell in the project folder and run the lines one after the other. After the first time, only the last one is needed.',
    fr: 'Il faut Windows, Python 3.11 et environ 2,5 Go d’espace libre. Pas de carte graphique. Ouvrez PowerShell dans le dossier du projet et lancez les lignes une par une. Ensuite, seule la dernière est nécessaire.',
  },
  source: { en: 'Get the code on GitHub', fr: 'Voir le code sur GitHub' },
  copy: { en: 'Copy', fr: 'Copier' },
  copied: { en: 'Copied', fr: 'Copié' },
  failed: { en: 'Select the text to copy it', fr: 'Sélectionnez le texte pour le copier' },
}
const purpose = [
  { en: 'Create the environment', fr: 'Créer l’environnement' },
  { en: 'Install the packages', fr: 'Installer les paquets' },
  { en: 'Start the app', fr: 'Lancer l’application' },
]

function Command({ line, label }: { line: string; label: string }) {
  const { t } = useLang()
  const [state, setState] = useState<'idle' | 'copied' | 'failed'>('idle')
  const copyLine = async () => {
    try {
      await navigator.clipboard.writeText(line)
      setState('copied')
    } catch { setState('failed') }
    setTimeout(() => setState('idle'), 2500)
  }
  return (
    <li>
      <span className="small">{label}</span>
      <pre><code>{line}</code></pre>
      <button className="small" onClick={copyLine} aria-label={`${t(copy.copy)}: ${label}`}>
        <span aria-live="polite">{state === 'idle' ? t(copy.copy) : t(copy[state])}</span>
      </button>
    </li>
  )
}

export function OwnVideo() {
  const { t } = useLang()
  return (
    <section id="own-video" className="section own-video">
      <div className="intro">
        <h2 data-rise>{t(copy.title)}</h2>
        <p className="lead" data-rise>{t(copy.lead)}</p>
      </div>
      <ol className="board">
        <li className="tile media choose" data-rise>
          <img src={asset('media/supermarket.jpg')} alt={t(copy.altRaw)} width="1280" height="720" loading="lazy" />
          <div className="words"><h3>{t(copy.choose)}</h3><p>{t(copy.chooseText)}</p></div>
        </li>
        <li className="tile media mark" data-rise>
          <img src={asset('media/app-zones.jpg')} alt={t(copy.altZones)} width="1452" height="816" loading="lazy" />
          <div className="words"><h3>{t(copy.mark)}</h3><p>{t(copy.markText)}</p></div>
        </li>
        <li className="tile on-blue run" data-rise>
          <h3>{t(copy.run)}</h3>
          <div><p className="big">{t(copy.minutes)}</p><p>{t(copy.runText)}</p></div>
        </li>
        <li className="tile media read" data-rise>
          <img src={asset('media/app-dashboard.jpg')} alt={t(copy.altHeat)} width="1440" height="862" loading="lazy" />
          <div className="words">
            <h3>{t(copy.read)}</h3>
            <p>{t(copy.readText)}</p>
          </div>
        </li>
      </ol>
      <p className="small caption">{t(copy.caption)}</p>
      <div className="tile on-dark install" data-rise>
        <div>
          <h3>{t(copy.install)}</h3>
          <p>{t(copy.installText)}</p>
          {author.github && <a className="button" href={author.github}>{t(copy.source)}</a>}
        </div>
        <ol>{commands.map((line, i) => <Command key={line} line={line} label={t(purpose[i])} />)}</ol>
      </div>
    </section>
  )
}

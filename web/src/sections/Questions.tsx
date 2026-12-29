import type { Text } from '../lib/analysis'
import { ClosingAction } from '../components/closing/ClosingAction'
import { useLang } from '../lib/i18n'
import './Questions.css'

const questions: { q: Text; a: Text }[] = [
  {
    q: { en: 'Is my video sent anywhere?', fr: 'Ma vidéo est-elle envoyée ?' },
    a: {
      en: 'No. “Try it live” downloads the software into your browser and works there. Your video is read from your disk, never uploaded, and forgotten when you close the page. The full app also works on your computer.',
      fr: 'Non. « Essayez en direct » télécharge le logiciel dans votre navigateur et travaille sur place. Votre vidéo est lue sur votre disque, jamais envoyée, et oubliée quand vous fermez la page. L’application complète tourne aussi sur votre ordinateur.',
    },
  },
  {
    q: { en: 'Does it know who people are?', fr: 'Reconnaît-elle les gens ?' },
    a: {
      en: 'No. There is no face recognition. The app gives each path a number and follows it by position and clothing colour, inside one video only. Two people in the same uniform can be confused.',
      fr: 'Non. Il n’y a pas de reconnaissance faciale. L’application donne un numéro à chaque trajectoire et la suit grâce à la position et à la couleur des vêtements, dans une seule vidéo. Deux personnes en uniforme peuvent être confondues.',
    },
  },
  {
    q: { en: 'Are faces hidden?', fr: 'Les visages sont-ils cachés ?' },
    a: {
      en: 'The annotated video blurs the upper part of everyone the app detects. Someone it misses is not blurred, so watch the video before you share it. Your original file stays unblurred on your computer.',
      fr: 'La vidéo annotée floute le haut de chaque personne détectée. Une personne manquée ne l’est pas : regardez la vidéo avant de la partager. Votre fichier d’origine reste non flouté sur votre ordinateur.',
    },
  },
  {
    q: { en: 'Can I trust the counts?', fr: 'Peut-on se fier aux chiffres ?' },
    a: {
      en: 'As an estimate, not as an exact head count. In a busy test shop the app found 42 paths where the truth was 32, and it reported too few stops. Someone who is lost and found again can count twice. Use the figures to compare shelves with each other.',
      fr: 'Comme une estimation, pas comme un compte exact. Dans un magasin test fréquenté, l’application a trouvé 42 trajectoires au lieu de 32, et trop peu d’arrêts. Une personne perdue puis retrouvée peut compter deux fois. Servez-vous des chiffres pour comparer les rayons entre eux.',
    },
  },
  {
    q: { en: 'Which camera works?', fr: 'Quelle caméra convient ?' },
    a: {
      en: 'One camera that stays still and sees the floor in front of the shelves. High up is best for paths and stops. A side view helps to notice arms reaching for high and middle shelves. People who are far away or partly hidden are still often missed.',
      fr: 'Une caméra immobile qui voit le sol devant les rayons. En hauteur, c’est mieux pour les trajectoires et les arrêts. Une vue de côté aide à voir les bras tendus vers les étagères hautes et moyennes. Les personnes éloignées ou en partie cachées sont encore souvent manquées.',
    },
  },
  {
    q: { en: 'Does a trip to the till mean a sale?', fr: 'Passer en caisse, est-ce acheter ?' },
    a: {
      en: 'No. The video shows that someone went to the till, not that they paid. Only your till data can confirm a sale. In the same way, a reaching arm does not say whether a product was taken.',
      fr: 'Non. La vidéo montre un passage en caisse, pas un paiement. Seules vos données de caisse confirment une vente. De même, un bras tendu ne dit pas si un produit a été pris.',
    },
  },
  {
    q: { en: 'How are staff left out?', fr: 'Comment exclure le personnel ?' },
    a: {
      en: 'Draw a staff zone, for example behind the till. Anyone who spends at least half their time there is left out of every figure. Only position counts, so an employee walking the aisles is still counted as a shopper.',
      fr: 'Dessinez une zone « Personnel », par exemple derrière la caisse. Toute personne qui y passe au moins la moitié de son temps est exclue de tous les chiffres. Seule la position compte : un employé qui circule en rayon reste compté comme client.',
    },
  },
  {
    q: { en: 'May I use it commercially?', fr: 'Peut-on l’utiliser commercialement ?' },
    a: {
      en: 'Not without checking the licences. Ultralytics YOLO is under AGPL-3.0, so a paid project should plan for an Ultralytics licence. The optional VideoMAE weights, used for detailed actions, are for non-commercial use only and would need replacing.',
      fr: 'Pas sans vérifier les licences. Ultralytics YOLO est sous AGPL-3.0 : pour un projet payant, prévoyez une licence Ultralytics. Les poids VideoMAE, facultatifs et utilisés pour les actions détaillées, sont réservés à un usage non commercial et devraient être remplacés.',
    },
  },
  {
    q: { en: 'What about privacy law?', fr: 'Et le RGPD ?' },
    a: {
      en: 'Filming shoppers in the EU falls under the GDPR. Before real use, settle how you inform people, the legal basis you rely on, and how long you keep the footage. This is a reminder, not legal advice.',
      fr: 'Filmer des clients relève du RGPD. Avant tout usage réel, réglez l’information des personnes, la base légale et la durée de conservation des vidéos. C’est un rappel, pas un conseil juridique.',
    },
  },
]

export function Questions() {
  const { t } = useLang()
  return (
    <section id="questions" className="section questions">
      <div className="board">
        <h2 data-rise>{t({ en: 'Fair questions', fr: 'Bonnes questions' })}</h2>
        <div className="list">
          {questions.map(({ q, a }, i) => (
            <details key={q.en} name="questions" open={i === 0} data-rise>
              <summary><span>{t(q)}</span><i aria-hidden="true" /></summary>
              <p>{t(a)}</p>
            </details>
          ))}
        </div>
      </div>
      <ClosingAction />
    </section>
  )
}

import type { Level, Point, Text } from '../../lib/analysis'
import type { ClipId } from '../../lib/clips'

export type Step = 'watch' | 'paths' | 'shelves' | 'heatmap' | 'advice' | 'zone'
export type DemoClip = Extract<ClipId, 'supermarket' | 'tableware'>

export const STEPS: { id: Step; tab: Text; title: Text; body: Text; next: Text }[] = [
  {
    id: 'watch',
    tab: { en: 'People', fr: 'Personnes' },
    title: { en: 'It finds each person', fr: 'Chaque personne est repérée' },
    body: {
      en: 'The software looks for people in the video, about eight times per second. Each blue frame is one person it found.',
      fr: 'Le logiciel cherche les personnes dans la vidéo, environ huit fois par seconde. Chaque cadre bleu est une personne trouvée.',
    },
    next: { en: 'Next: their paths', fr: 'Suite : leurs parcours' },
  },
  {
    id: 'paths',
    tab: { en: 'Paths', fr: 'Parcours' },
    title: { en: 'It follows where they walk', fr: 'Il suit leurs déplacements' },
    body: {
      en: 'The bold line shows where someone walked in the last 12 seconds. The thin lines are all the paths in the video.',
      fr: 'Le trait épais montre les 12 dernières secondes de marche. Les traits fins sont tous les parcours de la vidéo.',
    },
    next: { en: 'Next: the shelves', fr: 'Suite : les rayons' },
  },
  {
    id: 'shelves',
    tab: { en: 'Shelves', fr: 'Rayons' },
    title: { en: 'It counts visits and stops', fr: 'Il compte visites et arrêts' },
    body: {
      en: 'Each blue area is the floor in front of a shelf. A person’s frame fills in once they have stayed long enough to count as a stop.',
      fr: 'Chaque surface bleue est le sol devant un rayon. Le cadre d’une personne se remplit dès qu’elle reste assez longtemps pour compter comme un arrêt.',
    },
    next: { en: 'Next: the heatmap', fr: 'Suite : la carte de chaleur' },
  },
  {
    id: 'heatmap',
    tab: { en: 'Heatmap', fr: 'Chaleur' },
    title: { en: 'It shows where time is spent', fr: 'Il montre où l’on passe du temps' },
    body: {
      en: 'The darker the blue, the more time people spent standing or walking there during the whole video.',
      fr: 'Plus le bleu est foncé, plus les personnes y ont passé de temps, debout ou en marchant, sur toute la vidéo.',
    },
    next: { en: 'Next: the advice', fr: 'Suite : les conseils' },
  },
  {
    id: 'advice',
    tab: { en: 'Advice', fr: 'Conseils' },
    title: { en: 'It says what to look at', fr: 'Il dit quoi regarder' },
    body: {
      en: 'Each shelf is compared with the others in the same store. A difference is only named if it is larger than the margin of error.',
      fr: 'Chaque rayon est comparé aux autres du même magasin. Un écart n’est signalé que s’il dépasse la marge d’erreur.',
    },
    next: { en: 'Next: draw your zone', fr: 'Suite : tracez votre zone' },
  },
  {
    id: 'zone',
    tab: { en: 'Your zone', fr: 'Votre zone' },
    title: { en: 'Now draw your own zone', fr: 'À vous de tracer une zone' },
    body: {
      en: 'Drag the zone or its corners, or drag on empty floor to draw a new one. The figures below are recalculated as you move it.',
      fr: 'Déplacez la zone ou ses coins, ou glissez sur le sol vide pour en tracer une autre. Les chiffres ci-dessous sont recalculés aussitôt.',
    },
    next: { en: 'Use it on your own video', fr: 'L’utiliser sur votre vidéo' },
  },
]

export const NOTES: Record<DemoClip, Text> = {
  supermarket: {
    en: 'A computer-generated store by NVIDIA with virtual shoppers, 3 minutes long. The software finds 40 paths where the exact records give 34: someone lost from view can be counted twice.',
    fr: 'Un magasin en images de synthèse de NVIDIA, avec des clients virtuels, sur 3 minutes. Le logiciel trouve 40 parcours, contre 34 dans les données exactes : une personne perdue de vue peut être comptée deux fois.',
  },
  tableware: {
    en: 'A real shop, filmed for 65 seconds, with six shoppers. The software blurs the upper body of everyone it finds. “Arm out” means a hand reaches towards a shelf, not that a product was taken.',
    fr: 'Un vrai magasin, filmé pendant 65 secondes, avec six clients. Le logiciel floute le haut du corps de chaque personne trouvée. « Bras tendu » signale une main vers le rayon, pas un produit pris.',
  },
}

export const START_ZONE: Record<DemoClip, Point[]> = {
  supermarket: [[0.33, 0.22], [0.47, 0.22], [0.49, 0.52], [0.29, 0.52]],
  tableware: [[0.48, 0.34], [0.62, 0.34], [0.76, 0.66], [0.48, 0.66]],
}

export const TRAFFIC: Record<Level, Text> = {
  high: { en: 'Busy', fr: 'Très fréquenté' },
  average: { en: 'Usual traffic', fr: 'Passage habituel' },
  low: { en: 'Few visitors', fr: 'Peu visité' },
}
export const STOPPING: Record<Level | 'unknown', Text> = {
  high: { en: 'many stop', fr: 'beaucoup s’arrêtent' },
  average: { en: 'as many stop as elsewhere', fr: 'autant d’arrêts qu’ailleurs' },
  low: { en: 'few stop', fr: 'peu s’arrêtent' },
  unknown: { en: 'too few to judge stops', fr: 'trop peu pour juger les arrêts' },
}

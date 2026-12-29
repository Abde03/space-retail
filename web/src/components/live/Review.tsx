import { useEffect, useRef, useState, type RefObject } from 'react'
import { createPortal } from 'react-dom'
import { analyse, type Clip, type Point, type Zone } from '../../lib/analysis'
import { useLang } from '../../lib/i18n'
import { paint } from '../demo/scene'
import { ZoneEditor } from '../demo/ZoneEditor'

type Section = { id: string; number: number; name: string; polygon: Point[]; status: 'waiting' | 'accepted' | 'refused' }
const NEW: Point[] = [[0.35, 0.45], [0.65, 0.45], [0.65, 0.75], [0.35, 0.75]]

export function Review({ video, proposals, heading, onDone, onCancel }: {
  video: HTMLVideoElement; proposals: Point[][]; heading: RefObject<HTMLHeadingElement | null>
  onDone: (zones: Zone[]) => void; onCancel: () => void
}) {
  const { t, lang } = useLang()
  const [sections, setSections] = useState<Section[]>(() => proposals.map((polygon, i) =>
    ({ id: `s${i + 1}`, number: i + 1, name: '', polygon, status: 'waiting' })))
  const [at, setAt] = useState<string | null>(proposals.length ? 's1' : null)
  const [editing, setEditing] = useState(false)
  const [layer, setLayer] = useState<HTMLElement | null>(null)
  const canvas = useRef<HTMLCanvasElement>(null)
  const current = sections.find((s) => s.id === at)
  const named = (s: Section) => s.name.trim() || t({ en: `Shelf ${s.number}`, fr: `Rayon ${s.number}` })
  const zone = (s: Section): Zone => ({
    id: s.id, kind: 'shelf', polygon: s.polygon,
    name: s.name.trim() ? { en: s.name.trim(), fr: s.name.trim() } : { en: `Shelf ${s.number}`, fr: `Rayon ${s.number}` },
  })
  const accepted = sections.filter((s) => s.status === 'accepted')
  const waiting = sections.filter((s) => s.status === 'waiting').length

  useEffect(() => setLayer(document.getElementById('review-stage')), [])
  useEffect(() => {
    const c = canvas.current
    if (!c) return
    const clip: Clip = {
      id: 'live', width: video.videoWidth, height: video.videoHeight, duration: 1, dt: 1, zones: [], gestures: [], tracks: [],
    }
    const draw = () => paint(c, {
      clip, step: 'zone', zones: sections.filter((s) => s.status !== 'refused' || s.id === at).map(zone),
      analysis: analyse(clip), stopS: 3, staff: new Set(), heat: c, focus: null, mine: at,
      words: { armOut: '', staff: '', seconds: String, zone: (z) => t(z.name) },
    }, 0)
    draw()
    const resized = new ResizeObserver(draw)
    resized.observe(c)
    return () => resized.disconnect()
  })

  const change = (id: string, part: Partial<Section>) =>
    setSections((all) => all.map((s) => (s.id === id ? { ...s, ...part } : s)))
  const go = (id: string | null) => { setAt(id); setEditing(false) }
  const decide = (status: 'accepted' | 'refused') => {
    change(current!.id, { status })
    go(sections.find((s) => s.status === 'waiting' && s.id !== current!.id)?.id ?? null)
    heading.current?.focus({ preventScroll: true })
  }
  const add = () => {
    const number = Math.max(0, ...sections.map((s) => s.number)) + 1, id = `s${number}`
    setSections([...sections, { id, number, name: '', polygon: NEW, status: 'waiting' }])
    setAt(id)
    setEditing(true)
  }
  const words = {
    waiting: t({ en: 'To check', fr: 'À vérifier' }), accepted: t({ en: 'Accepted', fr: 'Accepté' }), refused: t({ en: 'Refused', fr: 'Refusé' }),
  }

  return (
    <>
      {layer && createPortal(<>
        <canvas ref={canvas} role="img" aria-label={t({ en: 'First image of your video with the floor zones drawn on it', fr: 'Première image de votre vidéo avec les zones dessinées au sol' })} />
        {editing && current && <ZoneEditor polygon={current.polygon} onChange={(polygon) => change(current.id, { polygon })} />}
      </>, layer)}
      <div className="panel review">
        {current ? <>
          <h3 ref={heading} tabIndex={-1}>{t({ en: 'Is this the floor in front of a shelf?', fr: 'Est-ce le sol devant un rayon ?' })}</h3>
          <p>{editing
            ? t({ en: 'Drag the corners, or drag on empty floor to draw the zone again.', fr: 'Déplacez les coins, ou glissez sur le sol vide pour redessiner la zone.' })
            : t({ en: 'Look at the blue zone in the picture. Shoppers standing in it count as visitors of this shelf.', fr: 'Regardez la zone bleue sur l’image. Un client qui s’y trouve compte comme visiteur de ce rayon.' })}</p>
          <label className="review-name">
            <span className="small">{t({ en: 'Name', fr: 'Nom' })}</span>
            <input type="text" name="shelf" autoComplete="off" maxLength={24} value={current.name} placeholder={named({ ...current, name: '' })}
              onChange={(e) => change(current.id, { name: e.currentTarget.value })} />
          </label>
          <div className="review-actions">
            <button type="button" className="button" onClick={() => decide('accepted')}>{t({ en: 'Accept', fr: 'Accepter' })}</button>
            <button type="button" aria-pressed={editing} onClick={() => setEditing(!editing)}>{t({ en: 'Correct', fr: 'Corriger' })}</button>
            <button type="button" onClick={() => decide('refused')}>{t({ en: 'Refuse', fr: 'Refuser' })}</button>
          </div>
        </> : <>
          <h3 ref={heading} tabIndex={-1}>{sections.length
            ? t({ en: 'All zones are checked', fr: 'Toutes les zones sont vérifiées' })
            : t({ en: 'No shelf found', fr: 'Aucun rayon trouvé' })}</h3>
          <p>{sections.length
            ? t({ en: 'Select a shelf below to change it, or start the analysis.', fr: 'Choisissez un rayon ci-dessous pour le modifier, ou lancez l’analyse.' })
            : t({ en: 'Add a zone yourself, or start without one: you still get paths and a heatmap.', fr: 'Ajoutez une zone vous-même, ou continuez sans : vous aurez les parcours et la carte de chaleur.' })}</p>
        </>}
        <ul className="review-list">
          {sections.map((s) => (
            <li key={s.id}>
              <button type="button" aria-current={s.id === at || undefined} onClick={() => go(s.id)}>
                <span>{named(s)}</span><span className="small">{words[s.status]}</span>
              </button>
            </li>
          ))}
        </ul>
        <button type="button" className="reset" onClick={add}>{t({ en: 'Add a zone', fr: 'Ajouter une zone' })}</button>
        <div className="next review-start">
          {waiting > 0 && <p className="small" role="status">{lang === 'fr'
            ? `Encore ${waiting} à vérifier` : `${waiting} left to check`}</p>}
          <button type="button" className="button" disabled={waiting > 0} onClick={() => onDone(accepted.map(zone))}>
            {t({ en: 'Start the analysis', fr: 'Lancer l’analyse' })}</button>
          <button type="button" className="reset" onClick={onCancel}>{t({ en: 'Choose another video', fr: 'Choisir une autre vidéo' })}</button>
        </div>
      </div>
    </>
  )
}

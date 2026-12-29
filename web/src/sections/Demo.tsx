import { useCallback, useMemo, useRef, useState, type KeyboardEvent } from 'react'
import { Panel } from '../components/demo/Panel'
import { Player } from '../components/demo/Player'
import { heatImage, inside, type Scene } from '../components/demo/scene'
import { NOTES, START_ZONE, STEPS, type DemoClip, type Step } from '../components/demo/text'
import { ZoneEditor } from '../components/demo/ZoneEditor'
import { analyse, heatmap, type Clip, type Point, type Zone } from '../lib/analysis'
import { CLIPS, useClip } from '../lib/clips'
import { useLang } from '../lib/i18n'
import './Demo.css'

const MINE = 'mine'
const clips = CLIPS.filter((c): c is typeof c & { id: DemoClip } => c.id in NOTES)

export function Demo() {
  const { t } = useLang()
  const [id, setId] = useState<DemoClip>('supermarket')
  const [step, setStep] = useState<Step>('watch')
  const [stopS, setStopS] = useState(3)
  const { clip, failed } = useClip(id)
  const work = useRef<HTMLDivElement>(null)
  const index = STEPS.findIndex((s) => s.id === step)
  const current = STEPS[index]

  const open = (next: Step) => {
    setStep(next)
    document.getElementById(`tab-${next}`)?.focus({ preventScroll: true })
  }
  const keys = (e: KeyboardEvent) => {
    const to = { ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: STEPS.length - 1 }[e.key]
    if (to === undefined) return
    e.preventDefault()
    open(STEPS[(to + STEPS.length) % STEPS.length].id)
  }
  const next = () => {
    open(STEPS[index + 1].id)
    // On a phone the button sits below the video: bring the video back.
    if (work.current!.getBoundingClientRect().top < 0) work.current!.scrollIntoView({ block: 'start' })
  }

  return (
    <section id="demo" className="section demo">
      <div className="demo-intro">
        <h2 data-rise>{t({ en: 'See what it finds', fr: 'Voyez-le à l’œuvre' })}</h2>
        <p className="lead" data-rise>{t({
          en: 'Go through the six views to see what the software gets from one camera, then draw a zone of your own.',
          fr: 'Parcourez les six vues pour voir ce que le logiciel tire d’une seule caméra, puis tracez votre propre zone.',
        })}</p>
      </div>
      <div className="workspace" ref={work} data-ui>
        <div className="tabs" role="tablist" aria-label={t({ en: 'Views of the demo', fr: 'Vues de la démo' })} onKeyDown={keys}>
          {STEPS.map((s) => (
            <button type="button" key={s.id} id={`tab-${s.id}`} role="tab" aria-selected={s.id === step} aria-controls="demo-panel"
              tabIndex={s.id === step ? 0 : -1} onClick={() => setStep(s.id)}>{t(s.tab)}</button>
          ))}
        </div>
        {clip
          ? <Workspace key={id} clip={clip} id={id} step={step} stopS={stopS} onStopS={setStopS} onNext={next} current={current} />
          : <p className="loading" role={failed ? 'alert' : 'status'}>{failed
            ? t({ en: 'The demo could not be loaded. Check your connection, then reload the page.', fr: 'La démo n’a pas pu être chargée. Vérifiez votre connexion, puis rechargez la page.' })
            : t({ en: 'Loading the demo…', fr: 'Chargement de la démo…' })}</p>}
        <div className="source">
          <div className="clips" role="group" aria-label={t({ en: 'Choose a video', fr: 'Choisir une vidéo' })}>
            {clips.map((c) => <button type="button" key={c.id} aria-pressed={c.id === id} onClick={() => setId(c.id)}>{t(c.name)}</button>)}
          </div>
          <p className="small">{t(NOTES[id])}</p>
        </div>
      </div>
    </section>
  )
}

function Workspace({ clip, id, step, stopS, onStopS, onNext, current }: {
  clip: Clip; id: DemoClip; step: Step; stopS: number; onStopS: (s: number) => void
  onNext: () => void; current: (typeof STEPS)[number]
}) {
  const { t, num } = useLang()
  const [polygon, setPolygon] = useState<Point[]>(START_ZONE[id])
  const [kind, setKind] = useState<'shelf' | 'staff'>('shelf')
  const [focus, setFocus] = useState<string | null>(null)
  const [inView, setInView] = useState(0)
  const editing = step === 'zone'

  const zones = useMemo<Zone[]>(() => editing
    ? [...clip.zones, { id: MINE, kind, polygon, name: { en: 'Your zone', fr: 'Votre zone' } }]
    : clip.zones, [clip, editing, kind, polygon])
  const analysis = useMemo(() => analyse(clip, zones, stopS), [clip, zones, stopS])
  const heat = useMemo(() => heatImage(heatmap(clip)), [clip])
  const staff = useMemo(() => new Set(editing && kind === 'staff'
    ? clip.tracks.filter(({ samples }) => samples.filter((s) =>
      inside(polygon, s.x / clip.width, s.y / clip.height)).length >= samples.length / 2).map((x) => x.id)
    : []), [clip, editing, kind, polygon])

  const scene: Scene = {
    clip, step, zones, analysis, stopS, staff, heat,
    focus: focus ?? (step === 'advice' ? analysis.insights[0]?.zone.id ?? null : null),
    mine: editing ? MINE : null,
    words: {
      armOut: t({ en: 'arm out', fr: 'bras tendu' }), staff: t({ en: 'Staff', fr: 'Personnel' }),
      seconds: (s) => `${num(Math.floor(s))} s`, zone: (z) => t(z.name),
    },
  }
  const show = useCallback((n: number) => setInView(n), [])

  return (
    <>
      <Player scene={scene} onInView={show}>
        {editing && <ZoneEditor polygon={polygon} onChange={setPolygon} />}
      </Player>
      <div className="panel" id="demo-panel" role="tabpanel" aria-labelledby={`tab-${step}`}>
        <h3>{t(current.title)}</h3>
        <p>{t(current.body)}</p>
        <Panel step={step} analysis={analysis} inView={inView} stopS={stopS} onStopS={onStopS} onFocus={setFocus}
          mine={MINE} kind={kind} onKind={setKind} onReset={() => { setPolygon(START_ZONE[id]); setKind('shelf') }} />
        {editing ? <a className="button next" href="#own-video">{t(current.next)}</a>
          : <button type="button" className="button next" onClick={onNext}>{t(current.next)}</button>}
      </div>
    </>
  )
}

import { useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from 'react'
import { Panel } from '../components/demo/Panel'
import { Player, stageSize } from '../components/demo/Player'
import { heatImage, type Scene } from '../components/demo/scene'
import { STEPS, type Step } from '../components/demo/text'
import { Review } from '../components/live/Review'
import { drawLive, newTrails } from '../components/live/draw'
import { analyse, heatmap, type Clip, type Point, type Zone } from '../lib/analysis'
import { asset, loadClip } from '../lib/clips'
import { useLang } from '../lib/i18n'
import { analyseVideo, findShelves, load, seek, stop, supported, type Live as Moment } from '../live/engine'
import { floorInFront } from '../live/shelves'
import './Live.css'

const SAMPLE = { id: 'supermarket', start: 30, seconds: 20 } as const
const OWN_SECONDS = 30, MIN_SECONDS = 3

type Source = { own: boolean; src: string; start: number; seconds: number }
type Problem = 'video' | 'short' | 'failed'
type Stage =
  | { name: 'choose'; problem?: Problem }
  | { name: 'prepare'; doing: 'open' | 'download' | 'shelves' }
  | { name: 'review'; proposals: Point[][] }
  | { name: 'run' }
  | { name: 'results'; clip: Clip; size: number }

const isPhone = () => matchMedia('(pointer: coarse)').matches && Math.min(screen.width, screen.height) < 600

export function Live() {
  const { t, num } = useLang()
  const [stage, setStage] = useState<Stage>({ name: 'choose' })
  const [source, setSource] = useState<Source | null>(null)
  const [progress, setProgress] = useState(0)
  const [shape, setShape] = useState(16 / 9)
  const [counts, setCounts] = useState({ inView: 0, total: 0 })
  const [able] = useState(() => ({ phone: isPhone(), browser: supported() }))
  const video = useRef<HTMLVideoElement>(null)
  const canvas = useRef<HTMLCanvasElement>(null)
  const heading = useRef<HTMLHeadingElement>(null)
  const work = useRef<HTMLDivElement>(null)
  const task = useRef<AbortController | null>(null)

  useEffect(() => () => { task.current?.abort(); stop() }, [])
  const own = source?.own ? source.src : null
  useEffect(() => () => { if (own) URL.revokeObjectURL(own) }, [own])
  // Keyboard and screen reader users follow the change of step.
  const first = useRef(true)
  useEffect(() => {
    if (first.current) { first.current = false; return }
    heading.current?.focus({ preventScroll: true })
    if (work.current!.getBoundingClientRect().top < 0) work.current!.scrollIntoView({ block: 'start' })
  }, [stage.name])

  const restart = (problem?: Problem) => {
    task.current?.abort()
    setSource(null)
    setStage({ name: 'choose', problem })
  }
  /** Runs one step. A stopped step stays silent; a failed one goes back with a message. */
  const attempt = async (step: (signal: AbortSignal) => Promise<void>) => {
    const control = new AbortController()
    task.current = control
    try {
      await step(control.signal)
    } catch (error) {
      if (control.signal.aborted) return
      console.error(error)
      const kind = error instanceof Error ? error.message : ''
      restart(kind === 'video' || kind === 'short' ? kind : 'failed')
    }
  }

  const run = async (from: Source, zones: Zone[], signal: AbortSignal) => {
    setProgress(0)
    setStage({ name: 'prepare', doing: 'download' })
    await load('people', (share) => { if (!signal.aborted) setProgress(share) })
    signal.throwIfAborted()
    setCounts({ inView: 0, total: 0 })
    setProgress(0)
    setStage({ name: 'run' })
    const v = video.current!, trails = newTrails(), seen = new Set<number>()
    const { clip, size } = await analyseVideo(v, from.start, from.seconds, zones, signal, (moment: Moment) => {
      if (canvas.current) drawLive(canvas.current, v.videoWidth, v.videoHeight, moment, trails, zones)
      moment.image.close()
      moment.people.forEach((p) => seen.add(p.id))
      setCounts({ inView: moment.people.length, total: seen.size })
      setProgress((moment.time + 0.125) / from.seconds)
    })
    signal.throwIfAborted()
    setStage({ name: 'results', clip, size })
  }

  const open = (src: string) => new Promise<HTMLVideoElement>((done, fail) => {
    const v = video.current!
    v.onloadeddata = () => {
      if (!v.videoWidth) return fail(new Error('video'))
      setShape(v.videoWidth / v.videoHeight)
      done(v)
    }
    v.onerror = () => fail(new Error('video'))
    v.src = src
    v.load()
  })

  const trySample = () => attempt(async (signal) => {
    const from: Source = { own: false, src: asset(`media/${SAMPLE.id}.mp4`), start: SAMPLE.start, seconds: SAMPLE.seconds }
    setSource(from)
    setStage({ name: 'prepare', doing: 'open' })
    const [clip, v] = await Promise.all([loadClip(SAMPLE.id), open(from.src)])
    await seek(v, from.start)
    signal.throwIfAborted()
    await run(from, clip.zones, signal)
  })

  const tryOwn = (file: File) => attempt(async (signal) => {
    const src = URL.createObjectURL(file)
    setSource({ own: true, src, start: 0, seconds: OWN_SECONDS })
    setStage({ name: 'prepare', doing: 'open' })
    const v = await open(src)
    signal.throwIfAborted()
    if (v.duration < MIN_SECONDS) throw new Error('short')
    const seconds = Math.min(OWN_SECONDS, v.duration)
    setSource({ own: true, src, start: 0, seconds })
    setProgress(0)
    setStage({ name: 'prepare', doing: 'download' })
    await load('shelves', (share) => { if (!signal.aborted) setProgress(share) })
    signal.throwIfAborted()
    setStage({ name: 'prepare', doing: 'shelves' })
    const masks = await findShelves(v, seconds)
    signal.throwIfAborted()
    setStage({ name: 'review', proposals: floorInFront(masks).filter((p): p is Point[] => !!p) })
    load('people').catch(() => {}) // meanwhile; `run` asks again and reports a failure
  })

  const busy = stage.name === 'prepare' || stage.name === 'run'
  const doing = stage.name !== 'prepare' ? null : {
    open: t({ en: 'Opening the video…', fr: 'Ouverture de la vidéo…' }),
    download: t({ en: 'Downloading the software…', fr: 'Téléchargement du logiciel…' }),
    shelves: t({ en: 'Looking for shelves…', fr: 'Recherche des rayons…' }),
  }[stage.doing]

  return (
    <section id="live" className="section try-live">
      <div className="demo-intro">
        <h2 data-rise>{t({ en: 'Try it live', fr: 'Essayez en direct' })}</h2>
        <p className="lead" data-rise>{t({
          en: 'Here the analysis runs for real, on your computer. Watch it follow shoppers in a sample, or give it a video of yours.',
          fr: 'Ici, l’analyse tourne pour de vrai, sur votre ordinateur. Regardez-la suivre des clients dans un extrait, ou donnez-lui une de vos vidéos.',
        })}</p>
      </div>

      <div ref={work} className="live-work">
        {stage.name === 'choose' && (able.phone || !able.browser
          ? <Unable phone={able.phone} />
          : <Choose problem={stage.problem} heading={heading} onSample={trySample} onFile={tryOwn} />)}

        {/* One video element for every step before the results, so it is loaded only once. */}
        <div className="workspace" data-ui hidden={stage.name === 'choose' || stage.name === 'results'}>
          <div className="player">
            <div className="stage" style={stageSize(shape)}>
              <video ref={video} muted playsInline preload="auto" aria-hidden="true" tabIndex={-1} />
              {stage.name === 'run' && <canvas ref={canvas} role="img" aria-label={t({
                en: 'The video, with a frame around each person as they are found',
                fr: 'La vidéo, avec un cadre autour de chaque personne dès qu’elle est trouvée',
              })} />}
              {stage.name === 'review' && <div id="review-stage" className="review-stage" />}
            </div>
            {busy && <progress className="live-progress" max={1} aria-label={doing ?? t({ en: 'Analysis', fr: 'Analyse' })}
              value={stage.name === 'run' || (stage.name === 'prepare' && stage.doing === 'download') ? progress : undefined} />}
          </div>
          {busy && (
            <div className="panel">
              <h3 ref={heading} tabIndex={-1}>{doing ?? t({ en: 'Following people', fr: 'Suivi des personnes' })}</h3>
              {stage.name === 'run' ? <>
                <p>{t({
                  en: 'Each frame is one person, found as the video plays. On a slower computer the video slows down to wait.',
                  fr: 'Chaque cadre est une personne, trouvée pendant la lecture. Sur un ordinateur plus lent, la vidéo ralentit pour attendre.',
                })}</p>
                <dl className="numbers">
                  <div><dt>{t({ en: 'In view right now', fr: 'À l’image en ce moment' })}</dt><dd>{num(counts.inView)}</dd></div>
                  <div><dt>{t({ en: 'Paths so far', fr: 'Parcours relevés' })}</dt><dd>{num(counts.total)}</dd></div>
                </dl>
                <p className="small">{t({
                  en: 'At the end, pieces of the same person’s path are joined, so the total goes down.',
                  fr: 'À la fin, les morceaux du parcours d’une même personne sont réunis : le total baisse.',
                })}</p>
              </> : <p role="status">{stage.name === 'prepare' && stage.doing === 'download'
                ? t({ en: 'This happens once. Your browser then keeps it for the next video.', fr: 'Une seule fois : votre navigateur le garde ensuite pour la prochaine vidéo.' })
                : t({ en: 'This takes a few seconds.', fr: 'Cela prend quelques secondes.' })}</p>}
              <button type="button" className="button dark next" onClick={() => restart()}>{t({ en: 'Stop', fr: 'Arrêter' })}</button>
            </div>
          )}
          {stage.name === 'review' && (
            <Review video={video.current!} proposals={stage.proposals} heading={heading} onCancel={() => restart()}
              onDone={(zones) => attempt((signal) => run(source!, zones, signal))} />
          )}
        </div>

        {stage.name === 'results' && source &&
          <Results clip={stage.clip} size={stage.size} source={source} heading={heading} onAgain={() => restart()} />}
      </div>
    </section>
  )
}

function Unable({ phone }: { phone: boolean }) {
  const { t } = useLang()
  return (
    <div className="tile on-blue live-unable">
      <h3>{phone
        ? t({ en: 'Open this page on a computer', fr: 'Ouvrez cette page sur un ordinateur' })
        : t({ en: 'This browser is too old for it', fr: 'Ce navigateur est trop ancien' })}</h3>
      <p>{phone
        ? t({ en: 'Analysing video is too heavy for a phone. The demo above shows the same results, already worked out.', fr: 'Analyser une vidéo est trop lourd pour un téléphone. La démo ci-dessus montre les mêmes résultats, déjà calculés.' })
        : t({ en: 'Try a recent version of Chrome, Edge, Firefox or Safari. The demo above works here.', fr: 'Essayez une version récente de Chrome, Edge, Firefox ou Safari. La démo ci-dessus fonctionne ici.' })}</p>
      <a className="button light" href="#demo">{t({ en: 'Go to the demo', fr: 'Aller à la démo' })}</a>
    </div>
  )
}

function Choose({ problem, heading, onSample, onFile }: {
  problem?: Problem; heading: React.RefObject<HTMLHeadingElement | null>; onSample: () => void; onFile: (f: File) => void
}) {
  const { t } = useLang()
  const [over, setOver] = useState(false)
  const message = problem && {
    video: t({ en: 'This video could not be read. Convert it to MP4 (H.264), then try again.', fr: 'Cette vidéo n’a pas pu être lue. Convertissez-la en MP4 (H.264), puis réessayez.' }),
    short: t({ en: 'This video is too short. Choose one of at least 3 seconds.', fr: 'Cette vidéo est trop courte. Choisissez-en une d’au moins 3 secondes.' }),
    failed: t({ en: 'The analysis stopped. Check your connection, then try again.', fr: 'L’analyse s’est arrêtée. Vérifiez votre connexion, puis réessayez.' }),
  }[problem]
  return (
    <>
      <h3 className="visually-hidden" ref={heading} tabIndex={-1}>{t({ en: 'Choose a video', fr: 'Choisissez une vidéo' })}</h3>
      {message && <p className="live-problem" role="alert">{message}</p>}
      <div className="live-choose">
        <div className="tile media live-sample">
          <img src={asset(`media/${SAMPLE.id}.jpg`)} alt={t({ en: 'A supermarket seen from above', fr: 'Un supermarché vu de haut' })} width="1280" height="720" loading="lazy" />
          <div className="words">
            <h3>{t({ en: 'A sample', fr: 'Un extrait' })}</h3>
            <p>{t({ en: '20 seconds of a busy supermarket, made by computer. Its shelves are already marked.', fr: '20 secondes d’un supermarché animé, en images de synthèse. Ses rayons sont déjà repérés.' })}</p>
            <button type="button" className="button" onClick={onSample}>{t({ en: 'Analyse the sample', fr: 'Analyser l’extrait' })}</button>
          </div>
        </div>
        <div className={`tile on-blue live-own${over ? ' over' : ''}`}
          onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); if (e.dataTransfer.files[0]) onFile(e.dataTransfer.files[0]) }}>
          <h3>{t({ en: 'Your own video', fr: 'Votre vidéo' })}</h3>
          <p className="live-promise">{t({ en: 'Your video stays on this computer.', fr: 'Votre vidéo reste sur cet ordinateur.' })}</p>
          <p>{t({
            en: 'Use a camera that does not move and sees the floor. The first 30 seconds are analysed. You check the shelves it finds before it starts.',
            fr: 'Il faut une caméra immobile qui voit le sol. Les 30 premières secondes sont analysées. Vous vérifiez les rayons trouvés avant le départ.',
          })}</p>
          <label className="button light">
            {t({ en: 'Choose a video', fr: 'Choisir une vidéo' })}
            <input type="file" accept="video/*" className="visually-hidden"
              onChange={(e) => { const f = e.currentTarget.files?.[0]; if (f) onFile(f) }} />
          </label>
        </div>
      </div>
      <p className="small live-size">{t({
        en: 'Starting downloads the software into your browser: about 15\u00a0MB for the sample, 35\u00a0MB for your own video.',
        fr: 'Au lancement, le logiciel se télécharge dans votre navigateur : environ 15\u00a0Mo pour l’extrait, 35\u00a0Mo pour votre vidéo.',
      })}</p>
    </>
  )
}

function Results({ clip, size, source, heading, onAgain }: {
  clip: Clip; size: number; source: Source; heading: React.RefObject<HTMLHeadingElement | null>; onAgain: () => void
}) {
  const { t, num, lang } = useLang()
  const steps = STEPS.filter((s) => s.id === 'paths' || s.id === 'heatmap'
    || (clip.zones.length > 0 && (s.id === 'shelves' || s.id === 'advice')))
  const [step, setStep] = useState<Step>('paths')
  const [stopS, setStopS] = useState(3)
  const [focus, setFocus] = useState<string | null>(null)
  const index = steps.findIndex((s) => s.id === step), current = steps[index]
  const analysis = useMemo(() => analyse(clip, clip.zones, stopS), [clip, stopS])
  const heat = useMemo(() => heatImage(heatmap(clip)), [clip])
  const media = useMemo(() => ({ src: source.src, start: source.start }), [source])
  const show = useCallback(() => {}, [])

  const open = (next: Step) => {
    setStep(next)
    document.getElementById(`live-tab-${next}`)?.focus({ preventScroll: true })
  }
  const keys = (e: KeyboardEvent) => {
    const to = { ArrowRight: index + 1, ArrowLeft: index - 1, Home: 0, End: steps.length - 1 }[e.key]
    if (to === undefined) return
    e.preventDefault()
    open(steps[(to + steps.length) % steps.length].id)
  }
  const scene: Scene = {
    clip, step, zones: clip.zones, analysis, stopS, heat, staff: new Set(), mine: null,
    focus: focus ?? (step === 'advice' ? analysis.insights[0]?.zone.id ?? null : null),
    words: { armOut: '', staff: '', seconds: (s) => `${num(Math.floor(s))} s`, zone: (z) => t(z.name) },
  }
  const next = steps[index + 1]
  return (
    <div className="workspace" data-ui>
      <div className="tabs" role="tablist" style={{ gridTemplateColumns: `repeat(${steps.length}, 1fr)` }}
        aria-label={t({ en: 'Your results', fr: 'Vos résultats' })} onKeyDown={keys}>
        {steps.map((s) => (
          <button type="button" key={s.id} id={`live-tab-${s.id}`} role="tab" aria-selected={s.id === step} aria-controls="live-panel"
            tabIndex={s.id === step ? 0 : -1} onClick={() => setStep(s.id)}>{t(s.tab)}</button>
        ))}
      </div>
      <Player scene={scene} media={media} onInView={show} />
      <div className="panel" id="live-panel" role="tabpanel" aria-labelledby={`live-tab-${step}`}>
        <h3 ref={heading} tabIndex={-1}>{t(current.title)}</h3>
        <p>{t(current.body)}</p>
        <Panel step={step} analysis={analysis} inView={0} stopS={stopS} onStopS={setStopS} onFocus={setFocus}
          mine="" kind="shelf" onKind={() => {}} onReset={() => {}}
          tooFew={lang === 'fr'
            ? 'Pas de conseil ici : il faut au moins 10 parcours et 3 rayons pour comparer. Le logiciel le dit au lieu de deviner.'
            : 'No advice here: comparing shelves takes at least 10 paths and 3 shelves. The software says so instead of guessing.'} />
        {next
          ? <button type="button" className="button next" onClick={() => open(next.id)}>{t(STEPS[STEPS.indexOf(next) - 1].next)}</button>
          : <button type="button" className="button next" onClick={onAgain}>{t({ en: 'Try another video', fr: 'Essayer une autre vidéo' })}</button>}
      </div>
      <div className="live-after">
        <p className="small">{lang === 'fr'
          ? `Calculé à l’instant par votre navigateur, sur ${num(clip.duration)} secondes d’images réduites à ${size} pixels. L’application complète voit mieux les personnes éloignées, repère les bras tendus et traite des vidéos entières.`
          : `Worked out just now by your browser, on ${num(clip.duration)} seconds of images scaled to ${size} pixels. The full app sees distant people better, notices reaching arms and handles whole videos.`}</p>
        <div>
          {next && <button type="button" className="reset" onClick={onAgain}>{t({ en: 'Try another video', fr: 'Essayer une autre vidéo' })}</button>}
          <a className="link" href="#own-video">{t({ en: 'Get the full app', fr: 'Obtenir l’application complète' })}</a>
        </div>
      </div>
    </div>
  )
}

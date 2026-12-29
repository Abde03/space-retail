import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { occupancy } from '../../lib/analysis'
import { asset } from '../../lib/clips'
import { useLang } from '../../lib/i18n'
import { reducedMotion } from '../../lib/reveal'
import { paint, type Scene } from './scene'

const BINS = 90
const clock = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`

export function Player({ scene, onInView, children }: {
  scene: Scene; onInView: (people: number) => void; children?: ReactNode
}) {
  const { t, num } = useLang()
  const { clip } = scene
  const video = useRef<HTMLVideoElement>(null)
  const canvas = useRef<HTMLCanvasElement>(null)
  const range = useRef<HTMLInputElement>(null)
  const time = useRef<HTMLSpanElement>(null)
  const played = useRef<SVGSVGElement>(null)
  const latest = useRef({ scene, onInView })
  latest.current = { scene, onInView }
  const wanted = useRef(!reducedMotion()) // what the visitor asked for; leaving the screen only pauses
  const [playing, setPlaying] = useState(false)
  const [broken, setBroken] = useState(false)

  useEffect(() => {
    const v = video.current!
    let frame = 0
    const tick = () => {
      const now = v.currentTime
      latest.current.onInView(paint(canvas.current!, latest.current.scene, now))
      range.current!.value = String(now)
      range.current!.setAttribute('aria-valuetext', clock(now))
      time.current!.textContent = clock(now)
      played.current!.style.clipPath = `inset(0 ${100 - (now / clip.duration) * 100}% 0 0)`
      frame = requestAnimationFrame(tick)
    }
    const seen = new IntersectionObserver(([e]) => {
      cancelAnimationFrame(frame)
      if (e.isIntersecting) {
        tick()
        if (wanted.current) v.play().catch(() => {})
      } else v.pause()
    }, { threshold: 0.15 })
    seen.observe(canvas.current!)
    return () => { cancelAnimationFrame(frame); seen.disconnect() }
  }, [clip])

  const toggle = () => {
    const v = video.current!
    wanted.current = v.paused
    if (v.paused) v.play().catch(() => {})
    else v.pause()
  }
  const people = useMemo(() => occupancy(clip, BINS), [clip])
  const most = Math.max(...people)
  const area = `M0 40${people.map((p, i) => `L${i} ${40 - (36 * p) / most}L${i + 1} ${40 - (36 * p) / most}`).join('')}L${BINS} 40Z`

  return (
    <div className="player">
      <div className="stage" style={{ aspectRatio: `${clip.width} / ${clip.height}` }}>
        <video ref={video} src={asset(`media/${clip.id}.mp4`)} poster={asset(`media/${clip.id}.jpg`)}
          muted loop playsInline preload="auto" aria-hidden="true" tabIndex={-1}
          onLoadedMetadata={(e) => { // skip an empty store at the beginning
            const first = Math.min(...clip.tracks.map((x) => x.samples[0].t))
            if (first > 1) e.currentTarget.currentTime = first + 3
          }}
          onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onError={() => setBroken(true)} />
        <canvas ref={canvas} role="img" aria-label={t({
          en: 'Store video with the software’s results drawn on top',
          fr: 'Vidéo du magasin avec les résultats du logiciel dessinés dessus',
        })} />
        {children}
        {broken && <p className="stage-message" role="alert">{t({
          en: 'The video could not be loaded. The figures still work.',
          fr: 'La vidéo n’a pas pu être chargée. Les chiffres restent disponibles.',
        })}</p>}
      </div>
      <div className="timeline">
        <button type="button" className="play" onClick={toggle}
          aria-label={playing ? t({ en: 'Pause', fr: 'Pause' }) : t({ en: 'Play', fr: 'Lire' })}>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path fill="currentColor" d={playing ? 'M6 4h4v16H6zM14 4h4v16h-4z' : 'M6 3l15 9-15 9z'} />
          </svg>
        </button>
        <span className="clock figures"><span ref={time}>0:00</span> / {clock(clip.duration)}</span>
        <div className="track">
          <svg viewBox={`0 0 ${BINS} 40`} preserveAspectRatio="none" aria-hidden="true"><path fill="#c6c6c6" d={area} /></svg>
          <svg ref={played} viewBox={`0 0 ${BINS} 40`} preserveAspectRatio="none" aria-hidden="true"><path fill="var(--blue)" d={area} /></svg>
          {clip.gestures.map((g, i) => <span key={i} className="gesture" aria-hidden="true" style={{
            left: `${(g.start / clip.duration) * 100}%`, width: `${((g.end - g.start) / clip.duration) * 100}%`,
          }} />)}
          <input ref={range} type="range" min={0} max={clip.duration} step={0.1} defaultValue={0}
            aria-label={t({ en: 'Position in the video', fr: 'Position dans la vidéo' })}
            onInput={(e) => { video.current!.currentTime = Number(e.currentTarget.value) }} />
        </div>
      </div>
      <p className="key small">
        <span>{t({ en: 'Height: people in view, up to', fr: 'Hauteur : personnes à l’image, jusqu’à' })} {num(Math.ceil(most))}</span>
        {clip.gestures.length > 0 && <span><i aria-hidden="true" />{t({ en: 'Arm out', fr: 'Bras tendu' })}</span>}
      </p>
    </div>
  )
}

import { useCallback, useEffect, useRef, useState } from 'react'
import type { Clip } from '../../lib/analysis'
import { asset } from '../../lib/clips'
import { useLang } from '../../lib/i18n'
import { prepare, sampleAt, tracePath } from '../../lib/paint'
import { reducedMotion } from '../../lib/reveal'

const START = 12 // a few paths are already on the floor
const TRAIL = 5 // seconds drawn at full strength

function paint(canvas: HTMLCanvasElement, clip: Clip, t: number) {
  const ctx = prepare(canvas, clip)
  ctx.lineJoin = ctx.lineCap = 'round'
  const line = (from: number, width: number, color: string) => {
    ctx.lineWidth = width
    ctx.strokeStyle = color
    for (const { samples } of clip.tracks) {
      tracePath(ctx, samples, from, t)
      ctx.stroke()
    }
  }
  line(0, 4, 'rgb(15 98 254 / 0.42)')
  line(t - TRAIL, 13, '#fff')
  line(t - TRAIL, 7, '#0f62fe')
  for (const { samples } of clip.tracks) {
    const s = sampleAt(samples, t)
    if (!s) continue
    ctx.lineWidth = 4
    ctx.strokeStyle = '#fff'
    ctx.strokeRect(s.x1, s.y1, s.x2 - s.x1, s.y - s.y1)
    ctx.fillStyle = '#fff'
    ctx.beginPath(); ctx.arc(s.x, s.y, 14, 0, 7); ctx.fill()
    ctx.fillStyle = '#0f62fe'
    ctx.beginPath(); ctx.arc(s.x, s.y, 9, 0, 7); ctx.fill()
  }
}

/** The supermarket clip with every recorded path drawn as the video plays. */
export function LivePaths({ clip }: { clip: Clip | null }) {
  const { t } = useLang()
  const video = useRef<HTMLVideoElement>(null)
  const canvas = useRef<HTMLCanvasElement>(null)
  const [wanted, setWanted] = useState(() => !reducedMotion())
  const [visible, setVisible] = useState(false)

  const draw = useCallback(() => {
    if (clip && video.current && canvas.current)
      paint(canvas.current, clip, video.current.currentTime || START)
  }, [clip])

  useEffect(() => {
    const seen = new IntersectionObserver(([e]) => setVisible(e.isIntersecting))
    seen.observe(video.current!)
    return () => seen.disconnect()
  }, [])

  useEffect(() => {
    const el = video.current!
    if (!wanted || !visible) { el.pause(); return }
    let current = true
    el.play().catch((e: DOMException) => {
      if (current && e.name === 'NotAllowedError') setWanted(false)
    })
    let id = 0
    const tick = () => { draw(); id = requestAnimationFrame(tick) }
    tick()
    return () => { current = false; cancelAnimationFrame(id) }
  }, [wanted, visible, draw])

  useEffect(() => {
    draw()
    const sized = new ResizeObserver(draw)
    sized.observe(canvas.current!)
    return () => sized.disconnect()
  }, [draw])

  return (
    <div className="live">
      <div className="live-frame">
        <video
          ref={video} src={asset('media/supermarket.mp4')} poster={asset('media/hero-poster.jpg')}
          muted loop playsInline preload="metadata" onSeeked={draw}
          onLoadedMetadata={(e) => { e.currentTarget.currentTime = START }}
          aria-label={t({
            en: 'Shoppers walking through a supermarket, seen from above, with the path of each one drawn on the floor',
            fr: 'Des clients marchent dans un supermarché vu de haut ; le trajet de chacun se dessine au sol',
          })}
        />
        <canvas ref={canvas} aria-hidden="true" />
      </div>
      <button className="live-toggle" onClick={() => setWanted((w) => !w)}>
        {wanted ? t({ en: 'Pause video', fr: 'Mettre en pause' }) : t({ en: 'Play video', fr: 'Lire la vidéo' })}
      </button>
    </div>
  )
}

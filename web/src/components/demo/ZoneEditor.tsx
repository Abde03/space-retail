import { useRef, type KeyboardEvent, type PointerEvent } from 'react'
import type { Point } from '../../lib/analysis'
import { useLang } from '../../lib/i18n'
import { inside } from './scene'

const clamp = (v: number) => Math.max(0, Math.min(1, v))
const CORNERS = [
  { en: 'Top left corner', fr: 'Coin en haut à gauche' },
  { en: 'Top right corner', fr: 'Coin en haut à droite' },
  { en: 'Bottom right corner', fr: 'Coin en bas à droite' },
  { en: 'Bottom left corner', fr: 'Coin en bas à gauche' },
]
const ARROWS: Record<string, Point> = {
  ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1],
}

/** Shift the whole outline, stopping at the edges of the image. */
function shift(polygon: Point[], dx: number, dy: number): Point[] {
  const xs = polygon.map((p) => p[0]), ys = polygon.map((p) => p[1])
  const x = Math.max(-Math.min(...xs), Math.min(1 - Math.max(...xs), dx))
  const y = Math.max(-Math.min(...ys), Math.min(1 - Math.max(...ys), dy))
  return polygon.map(([a, b]) => [a + x, b + y])
}

type Drag = { mode: 'move' | 'draw' | number; from: Point; start: Point[] }

export function ZoneEditor({ polygon, onChange }: { polygon: Point[]; onChange: (p: Point[]) => void }) {
  const { t } = useLang()
  const layer = useRef<HTMLDivElement>(null)
  const drag = useRef<Drag | null>(null)

  const point = (e: PointerEvent): Point => {
    const r = layer.current!.getBoundingClientRect()
    return [clamp((e.clientX - r.left) / r.width), clamp((e.clientY - r.top) / r.height)]
  }
  const down = (e: PointerEvent) => {
    if (e.button !== 0) return
    const from = point(e)
    const corner = (e.target as HTMLElement).closest<HTMLElement>('[data-corner]')?.dataset.corner
    const mode = corner === 'move' ? 'move' : corner ? Number(corner)
      : inside(polygon, ...from) ? 'move' : 'draw'
    drag.current = { mode, from, start: polygon }
    layer.current!.setPointerCapture(e.pointerId)
  }
  const move = (e: PointerEvent) => {
    const d = drag.current
    if (!d) return
    const [x, y] = point(e), [x0, y0] = d.from
    if (d.mode === 'move') onChange(shift(d.start, x - x0, y - y0))
    else if (d.mode === 'draw') {
      if (Math.abs(x - x0) < 0.02 || Math.abs(y - y0) < 0.02) return // a click, not a drawing
      const l = Math.min(x, x0), r = Math.max(x, x0), a = Math.min(y, y0), b = Math.max(y, y0)
      onChange([[l, a], [r, a], [r, b], [l, b]])
    } else {
      const next = [...d.start]
      const [cx, cy] = next[d.mode]
      next[d.mode] = [clamp(cx + x - x0), clamp(cy + y - y0)]
      onChange(next)
    }
  }
  const up = () => { drag.current = null }
  const key = (e: KeyboardEvent, corner: 'move' | number) => {
    const arrow = ARROWS[e.key]
    if (!arrow) return
    e.preventDefault()
    const size = e.shiftKey ? 0.05 : 0.01
    const dx = arrow[0] * size, dy = arrow[1] * size
    onChange(corner === 'move' ? shift(polygon, dx, dy)
      : polygon.map(([x, y], i) => (i === corner ? [clamp(x + dx), clamp(y + dy)] : [x, y])))
  }
  const centre: Point = [
    polygon.reduce((s, p) => s + p[0], 0) / polygon.length, polygon.reduce((s, p) => s + p[1], 0) / polygon.length]
  const place = ([x, y]: Point) => ({ left: `${x * 100}%`, top: `${y * 100}%` })
  const keys = t({ en: 'arrow keys to move', fr: 'flèches pour déplacer' })

  return (
    <div className="zone-editor" ref={layer} onPointerDown={down} onPointerMove={move}
      onPointerUp={up} onPointerCancel={up}>
      <button type="button" className="handle centre" data-corner="move" style={place(centre)}
        aria-label={`${t({ en: 'Whole zone', fr: 'Zone entière' })}, ${keys}`} onKeyDown={(e) => key(e, 'move')}>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor"
          d="M12 2l4 4h-3v5h5V8l4 4-4 4v-3h-5v5h3l-4 4-4-4h3v-5H6v3l-4-4 4-4v3h5V6H8z" /></svg>
      </button>
      {polygon.map((p, i) => (
        <button type="button" key={i} className="handle" data-corner={i} style={place(p)}
          aria-label={`${polygon.length === 4 ? t(CORNERS[i]) : t({
            en: `Corner ${i + 1} of ${polygon.length}`, fr: `Coin ${i + 1} sur ${polygon.length}`,
          })}, ${keys}`} onKeyDown={(e) => key(e, i)} />
      ))}
    </div>
  )
}

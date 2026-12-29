import type { Zone } from '../../lib/analysis'
import { traceZone } from '../../lib/paint'
import type { Live } from '../../live/engine'

const BLUE = '#0f62fe', TRAIL_S = 6

type Trails = Map<number, { t: number; x: number; y: number }[]>
export const newTrails = (): Trails => new Map()

/** The image just analysed, with what was found in it. */
export function drawLive(canvas: HTMLCanvasElement, width: number, height: number, { image, people, time }: Live,
  trails: Trails, zones: Zone[]) {
  const shown = canvas.clientWidth || width, ratio = Math.min(2, devicePixelRatio || 1)
  const w = Math.round(shown * ratio), h = Math.round((w * height) / width)
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h }
  const ctx = canvas.getContext('2d')!, px = width / shown
  ctx.setTransform(w / width, 0, 0, h / height, 0, 0)
  ctx.drawImage(image, 0, 0, width, height)
  ctx.lineJoin = ctx.lineCap = 'round'
  for (const zone of zones) {
    traceZone(ctx, zone.polygon, { width, height })
    ctx.strokeStyle = '#fff'
    ctx.lineWidth = 1.5 * px
    ctx.stroke()
  }
  for (const { id, box: [x1, y1, x2, y2] } of people) {
    const trail = (trails.get(id) ?? []).filter((p) => time - p.t <= TRAIL_S)
    trail.push({ t: time, x: (x1 + x2) / 2, y: y2 })
    trails.set(id, trail)
    ctx.beginPath()
    trail.forEach((p) => ctx.lineTo(p.x, p.y))
    for (const [colour, size] of [['#fff', 5], [BLUE, 3]] as const) {
      ctx.strokeStyle = colour
      ctx.lineWidth = size * px
      ctx.stroke()
    }
    ctx.lineWidth = 2.5 * px
    ctx.strokeRect(x1, y1, x2 - x1, y2 - y1)
  }
}

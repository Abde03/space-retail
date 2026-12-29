import type { Analysis, Clip, Point, Zone } from '../../lib/analysis'
import { prepare, sampleAt, tracePath, traceZone } from '../../lib/paint'
import type { Step } from './text'

const BLUE = '#0f62fe', INK = '#161616'
const TRAIL_S = 12

export type Scene = {
  clip: Clip
  step: Step
  zones: Zone[]
  analysis: Analysis
  stopS: number
  staff: Set<number>
  heat: HTMLCanvasElement
  /** Zone to bring forward: the one pointed at in the table, or the one advice is about. */
  focus: string | null
  mine: string | null
  words: { armOut: string; staff: string; seconds: (s: number) => string; zone: (z: Zone) => string }
}

/** The heatmap as an image: transparent where nobody went, then light to dark blue. */
export function heatImage({ cols, rows, cells }: { cols: number; rows: number; cells: Float32Array }) {
  const canvas = document.createElement('canvas')
  canvas.width = cols
  canvas.height = rows
  const ctx = canvas.getContext('2d')!
  const image = ctx.createImageData(cols, rows)
  cells.forEach((value, i) => {
    const v = Math.sqrt(value) // time is concentrated in a few spots: show the rest too
    image.data.set([
      Math.round(120 * (1 - v)), Math.round(169 - 140 * v), Math.round(255 - 147 * v),
      Math.round(235 * Math.min(1, v * 1.6)),
    ], i * 4)
  })
  ctx.putImageData(image, 0, 0)
  return canvas
}

export function inside(polygon: Point[], x: number, y: number) {
  let hit = false
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const [xi, yi] = polygon[i], [xj, yj] = polygon[j]
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit
  }
  return hit
}

/** Draw one moment of the clip. Returns how many people are in view. */
export function paint(canvas: HTMLCanvasElement, scene: Scene, t: number): number {
  const { clip, step, zones, analysis, words } = scene
  const ctx = prepare(canvas, clip)
  const px = clip.width / (canvas.clientWidth || clip.width) // one screen pixel, in clip pixels
  const font = 13 * px
  ctx.font = `600 ${font}px 'IBM Plex Sans', sans-serif`
  ctx.textBaseline = 'middle'
  ctx.lineJoin = 'round'
  ctx.lineCap = 'round'

  const label = (text: string, x: number, y: number, back: string, front = '#fff') => {
    const w = ctx.measureText(text).width + 12 * px, h = 22 * px
    const left = Math.max(0, Math.min(clip.width - w, x)), top = Math.max(0, Math.min(clip.height - h, y))
    ctx.fillStyle = back
    ctx.fillRect(left, top, w, h)
    ctx.fillStyle = front
    ctx.fillText(text, left + 6 * px, top + h / 2 + px)
  }

  if (step === 'heatmap') {
    ctx.fillStyle = 'rgba(255,255,255,.45)'
    ctx.fillRect(0, 0, clip.width, clip.height)
    ctx.imageSmoothingQuality = 'high'
    ctx.drawImage(scene.heat, 0, 0, clip.width, clip.height)
  }

  if (step === 'paths') {
    ctx.strokeStyle = BLUE
    ctx.globalAlpha = 0.4
    ctx.lineWidth = 1.25 * px
    for (const track of clip.tracks) { tracePath(ctx, track.samples, 0, clip.duration); ctx.stroke() }
    ctx.globalAlpha = 1
  }

  const withZones = step === 'shelves' || step === 'advice' || step === 'zone'
  if (withZones) for (const zone of zones) {
    const own = zone.id === scene.mine, front = own || zone.id === scene.focus
    traceZone(ctx, zone.polygon, clip)
    ctx.fillStyle = zone.kind === 'staff' ? INK : BLUE
    ctx.globalAlpha = front ? 0.42 : step === 'zone' ? 0.08 : 0.2
    ctx.fill()
    ctx.globalAlpha = 1
    ctx.strokeStyle = zone.kind === 'staff' ? INK : front ? BLUE : '#fff'
    ctx.lineWidth = (front ? 2.5 : 1.5) * px
    ctx.stroke()
  }

  let inView = 0
  for (const track of clip.tracks) {
    const s = sampleAt(track.samples, t)
    if (!s) continue
    inView++
    if (step === 'heatmap') continue
    const isStaff = scene.staff.has(track.id)
    if (step === 'paths') {
      tracePath(ctx, track.samples, t - TRAIL_S, t)
      ctx.strokeStyle = '#fff'
      ctx.lineWidth = 6 * px
      ctx.stroke()
      ctx.strokeStyle = BLUE
      ctx.lineWidth = 3.5 * px
      ctx.stroke()
      ctx.beginPath()
      ctx.arc(s.x, s.y, 6 * px, 0, 7)
      ctx.fillStyle = BLUE
      ctx.fill()
      ctx.strokeStyle = '#fff'
      ctx.lineWidth = 2 * px
      ctx.stroke()
      continue
    }
    const visit = withZones && !isStaff
      ? analysis.stops.find((v) => v.track === track.id && v.start + scene.stopS <= t && t < v.end) : undefined
    const colour = isStaff ? INK : BLUE
    const w = s.x2 - s.x1, h = s.y - s.y1
    if (visit) {
      ctx.globalAlpha = 0.55
      ctx.fillStyle = colour
      ctx.fillRect(s.x1, s.y1, w, h)
      ctx.globalAlpha = 1
    }
    ctx.strokeStyle = colour
    ctx.lineWidth = 2.5 * px
    ctx.strokeRect(s.x1, s.y1, w, h)
    const reaching = clip.gestures.some((g) => g.track === track.id && g.start <= t && t < g.end)
    const text = [isStaff && words.staff, visit && words.seconds(t - visit.start), reaching && words.armOut]
      .filter(Boolean).join(', ')
    if (text) label(text, s.x1 - 1.25 * px, s.y1 - 22 * px, colour)
  }

  if (withZones) for (const zone of zones) {
    if (step === 'zone' && zone.id !== scene.mine) continue
    const xs = zone.polygon.map((p) => p[0]), ys = zone.polygon.map((p) => p[1])
    const text = words.zone(zone)
    const x = ((Math.min(...xs) + Math.max(...xs)) / 2) * clip.width - ctx.measureText(text).width / 2
    // Your own zone has handles on its corners and centre: its name goes just above it.
    const y = zone.id === scene.mine ? Math.min(...ys) * clip.height - 44 * px
      : Math.max(...ys) * clip.height - 30 * px
    label(text, x, y, '#fff', INK)
  }
  return inView
}

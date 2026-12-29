import type { Clip, Point, Sample } from './analysis'

/** The latest sample at or before `t`, if it is recent enough for the person to still be in view. */
export function sampleAt(samples: Sample[], t: number, hold = 0.6): Sample | null {
  let low = 0, high = samples.length - 1, found = -1
  while (low <= high) {
    const mid = (low + high) >> 1
    if (samples[mid].t <= t + 0.001) { found = mid; low = mid + 1 } else high = mid - 1
  }
  return found >= 0 && t - samples[found].t <= hold ? samples[found] : null
}

/** Match the canvas to its displayed size; returns a context whose units are clip pixels. */
export function prepare(canvas: HTMLCanvasElement, clip: Clip): CanvasRenderingContext2D {
  const ratio = Math.min(devicePixelRatio || 1, 2)
  const w = Math.round(canvas.clientWidth * ratio), h = Math.round(canvas.clientHeight * ratio)
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h }
  const ctx = canvas.getContext('2d')!
  ctx.setTransform(1, 0, 0, 1, 0, 0)
  ctx.clearRect(0, 0, w, h)
  ctx.setTransform(w / clip.width, 0, 0, h / clip.height, 0, 0)
  return ctx
}

/** Line through the foot points between two times, broken where the person was out of view. */
export function tracePath(ctx: CanvasRenderingContext2D, samples: Sample[], from: number, to: number) {
  ctx.beginPath()
  let last: Sample | null = null
  for (const s of samples) {
    if (s.t < from) continue
    if (s.t > to) break
    if (last && s.t - last.t < 1.2) ctx.lineTo(s.x, s.y)
    else ctx.moveTo(s.x, s.y)
    last = s
  }
}

export function traceZone(ctx: CanvasRenderingContext2D, polygon: Point[], clip: Pick<Clip, 'width' | 'height'>) {
  ctx.beginPath()
  polygon.forEach(([x, y], i) => ctx[i ? 'lineTo' : 'moveTo'](x * clip.width, y * clip.height))
  ctx.closePath()
}

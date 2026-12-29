// What happens to the pixels before and after the models. No browser objects, so it can be tested.
import { iou, type Box, type Detection } from './tracker'
import { distinct, WORK_WIDTH, type Mask } from './shelves'

/** An image scaled to fit the model: input size, scaled size, margins and scale. */
export type Fit = { W: number; H: number; w: number; h: number; left: number; top: number; scale: number }
type Pixels = { data: Uint8ClampedArray; width: number; height: number }
type Output = { data: Float32Array; dims: readonly number[] }

const PERSON = 0, MIN_PERSON = 0.1, MIN_SHELF = 0.5, NMS = 0.7
const BINS = 12 * 4 * 4

export function fit(width: number, height: number, longSide: number): Fit {
  const scale = longSide / Math.max(width, height)
  const w = Math.round(width * scale), h = Math.round(height * scale)
  const W = Math.ceil(w / 32) * 32, H = Math.ceil(h / 32) * 32
  return { W, H, w, h, left: Math.round((W - w) / 2 - 0.1), top: Math.round((H - h) / 2 - 0.1), scale }
}

/** RGBA rows to three planes from 0 to 1. */
export function planes({ data, width, height }: Pixels, into?: Float32Array): Float32Array {
  const n = width * height, out = into?.length === 3 * n ? into : new Float32Array(3 * n)
  for (let i = 0, j = 0; i < n; i++, j += 4) {
    out[i] = data[j] / 255
    out[n + i] = data[j + 1] / 255
    out[2 * n + i] = data[j + 2] / 255
  }
  return out
}

type Raw = { box: Box; score: number; at: number }
/** Boxes above `least`, in model pixels, surest first, each object once. */
function boxes({ data: d, dims }: Output, classes: number, wanted: number, least: number): Raw[] {
  const n = dims[2], found: Raw[] = []
  for (let i = 0; i < n; i++) {
    const score = d[(4 + wanted) * n + i]
    if (score <= least) continue
    let best = true
    for (let c = 0; c < classes && best; c++) best = d[(4 + c) * n + i] <= score
    if (!best) continue
    const x = d[i], y = d[n + i], w = d[2 * n + i] / 2, h = d[3 * n + i] / 2
    found.push({ box: [x - w, y - h, x + w, y + h], score, at: i })
  }
  found.sort((a, b) => b.score - a.score)
  const kept: Raw[] = []
  for (const r of found) if (kept.every((k) => iou(k.box, r.box) <= NMS)) kept.push(r)
  return kept
}

/** Torso colours: 12 hues x 4 saturations x 4 brightnesses, as OpenCV bins them. */
function torso({ data, width, height }: Pixels, [x1, y1, x2, y2]: Box): Float64Array {
  const out = new Float64Array(BINS), w = x2 - x1, h = y2 - y1
  const top = Math.trunc(Math.max(0, y1 + 0.22 * h)), bottom = Math.min(height, Math.trunc(y1 + 0.55 * h))
  const left = Math.trunc(Math.max(0, x1 + 0.25 * w)), right = Math.min(width, Math.trunc(x2 - 0.25 * w))
  let n = 0
  for (let y = top; y < bottom; y++) for (let x = left; x < right; x++) {
    const i = (y * width + x) * 4, r = data[i], g = data[i + 1], b = data[i + 2]
    const v = Math.max(r, g, b), range = v - Math.min(r, g, b)
    const s = v ? Math.round((255 * range) / v) : 0
    let hue = 0
    if (range) hue = v === r ? (30 * (g - b)) / range : v === g ? 60 + (30 * (b - r)) / range : 120 + (30 * (r - g)) / range
    hue = Math.round(hue < 0 ? hue + 180 : hue) % 180
    out[Math.floor(hue / 15) * 16 + (s >> 6) * 4 + (v >> 6)]++
    n++
  }
  return n ? out.map((v) => v / n) : out
}

/** People in the image, in pixels of the original video. */
export function people(output: Output, image: Pixels, f: Fit, width: number, height: number): Detection[] {
  const raw = boxes(output, output.dims[1] - 4, PERSON, MIN_PERSON)
  return raw.map(({ box, score }, i) => {
    const [x1, y1, x2, y2] = box, cx = (x1 + x2) / 2, cy = y1 + 0.4 * (y2 - y1)
    const x = (v: number) => Math.max(0, Math.min(width, (v - f.left) / f.scale))
    const y = (v: number) => Math.max(0, Math.min(height, (v - f.top) / f.scale))
    return {
      box: [x(x1), y(y1), x(x2), y(y2)], score, colours: torso(image, box),
      hidden: raw.some(({ box: o }, j) => j !== i && o[0] < cx && cx < o[2] && o[1] < cy && cy < o[3] && o[3] > y2),
    }
  })
}

/** Shelf masks, WORK_WIDTH wide, surest first. */
export function shelves(output: Output, prototypes: Output, f: Fit): Mask[] {
  const [, count, ph, pw] = prototypes.dims, n = output.dims[2], d = output.data, p = prototypes.data
  const width = WORK_WIDTH, height = Math.round((WORK_WIDTH * f.h) / f.w)
  return distinct(boxes(output, 1, 0, MIN_SHELF).map(({ box, at }) => {
    const small = new Float32Array(ph * pw)
    for (let c = 0; c < count; c++) {
      const weight = d[(5 + c) * n + at]
      for (let i = 0; i < small.length; i++) small[i] += weight * p[c * ph * pw + i]
    }
    const data = new Uint8Array(width * height)
    for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
      const mx = f.left + ((x + 0.5) * f.w) / width, my = f.top + ((y + 0.5) * f.h) / height
      if (mx < box[0] || mx > box[2] || my < box[1] || my > box[3]) continue
      const sx = Math.max(0, Math.min(pw - 1, (mx * pw) / f.W - 0.5)), sy = Math.max(0, Math.min(ph - 1, (my * ph) / f.H - 0.5))
      const x0 = Math.floor(sx), y0 = Math.floor(sy), x1 = Math.min(pw - 1, x0 + 1), y1 = Math.min(ph - 1, y0 + 1)
      const ax = sx - x0, ay = sy - y0
      const value = (small[y0 * pw + x0] * (1 - ax) + small[y0 * pw + x1] * ax) * (1 - ay)
        + (small[y1 * pw + x0] * (1 - ax) + small[y1 * pw + x1] * ax) * ay
      data[y * width + x] = value > 0 ? 1 : 0
    }
    return { width, height, data }
  }))
}

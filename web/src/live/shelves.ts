// Browser version of space_retail/shelves.py: from shelf outlines to floor zones.
// shelves.test.ts checks it against Python on the same masks.
import type { Point } from '../lib/analysis'

/** 1 where there is shelf. */
export type Mask = { width: number; height: number; data: Uint8Array }

export const WORK_WIDTH = 480
export const REACH = { narrow: 0.1, normal: 0.22, wide: 0.32 }
const REACH_IN = 0.08, MAX_OVERLAP = 0.5

/** Drop shelves mostly covered by a surer one. `masks`: surest first. */
export function distinct(masks: Mask[]): Mask[] {
  const kept: Mask[] = []
  for (const m of masks) {
    const size = area(m)
    if (size && kept.every((k) => m.data.reduce((s, v, i) => s + (v & k.data[i]), 0) <= MAX_OVERLAP * size)) kept.push(m)
  }
  return kept
}
export const area = (m: Mask) => m.data.reduce((s, v) => s + v, 0)

/** Distance from each pixel to the nearest pixel where `zero` holds (exact, two passes). */
function distances(width: number, height: number, zero: (i: number) => boolean): Float32Array {
  const far = 1e10, out = new Float64Array(width * height)
  for (let i = 0; i < out.length; i++) out[i] = zero(i) ? 0 : far
  const size = Math.max(width, height), f = new Float64Array(size)
  const v = new Int32Array(size), z = new Float64Array(size + 1)
  const pass = (n: number, start: number, step: number) => {
    for (let q = 0; q < n; q++) f[q] = out[start + q * step]
    let k = 0
    v[0] = 0; z[0] = -Infinity; z[1] = Infinity
    for (let q = 1; q < n; q++) {
      let s = 0
      do { s = (f[q] + q * q - f[v[k]] - v[k] * v[k]) / (2 * q - 2 * v[k]) } while (s <= z[k] && --k >= 0)
      v[++k] = q; z[k] = s; z[k + 1] = Infinity
    }
    k = 0
    for (let q = 0; q < n; q++) {
      while (z[k + 1] < q) k++
      out[start + q * step] = (q - v[k]) ** 2 + f[v[k]]
    }
  }
  for (let x = 0; x < width; x++) pass(height, x, width)
  for (let y = 0; y < height; y++) pass(width, y * width, 1)
  return Float32Array.from(out, Math.sqrt)
}

/** Distance from each shelf pixel to the shelf's outline. A shelf cut off by the left or right
 * side of the image has no outline there; the bottom does count. */
function depthInside(m: Mask): Float32Array {
  const { width: w, height: h } = m, gap = Math.floor(w / 40)
  const at = (i: number) => {
    const y = Math.floor(i / w), x = Math.max(gap, Math.min(w - gap - 1, i % w))
    return y < h && m.data[y * w + x] === 1
  }
  return distances(w, h + 1, (i) => !at(i))
}

/** 5 x 5 opening: removes thin strips. The sides of the image do not wear away. */
function open(m: Mask): Mask {
  const { width: w, height: h } = m
  const pass = (from: Uint8Array, wanted: number) => {
    let data = from
    for (const horizontal of [true, false]) {
      const next = new Uint8Array(data.length)
      for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
        let hit = false
        for (let d = -2; d <= 2 && !hit; d++) {
          const a = horizontal ? x + d : x, b = horizontal ? y : y + d
          hit = a >= 0 && a < w && b >= 0 && b < h && data[b * w + a] === wanted
        }
        next[y * w + x] = hit ? wanted : 1 - wanted
      }
      data = next
    }
    return data
  }
  return { ...m, data: pass(pass(m.data, 0), 1) }
}

const AROUND = [[1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1]]
const polygonArea = (p: Point[]) =>
  Math.abs(p.reduce((s, [x, y], i) => { const [a, b] = p[(i + 1) % p.length]; return s + x * b - a * y }, 0)) / 2

/** Outer outlines of all patches, as lists of pixels. */
function outlines({ width: w, height: h, data }: Mask): Point[][] {
  const seen = new Uint8Array(data.length), out: Point[][] = []
  const on = (x: number, y: number) => x >= 0 && x < w && y >= 0 && y < h && data[y * w + x] === 1
  for (let i = 0; i < data.length; i++) {
    if (!data[i] || seen[i]) continue
    const stack = [i]
    seen[i] = 1
    while (stack.length) {
      const p = stack.pop()!, x = p % w, y = (p - x) / w
      for (const [dx, dy] of AROUND) if (on(x + dx, y + dy) && !seen[p + dy * w + dx]) {
        seen[p + dy * w + dx] = 1
        stack.push(p + dy * w + dx)
      }
    }
    // Walk around the patch from its first pixel, always turning as far left as possible.
    const start: Point = [i % w, Math.floor(i / w)], line: Point[] = []
    let [x, y] = start, from = 4, firstMove = -1
    for (let guard = 0; guard < 4 * data.length; guard++) {
      let move = -1
      for (let k = 1; k <= 8; k++) {
        const d = (from + k) % 8
        if (on(x + AROUND[d][0], y + AROUND[d][1])) { move = d; break }
      }
      if (move < 0 || (x === start[0] && y === start[1] && move === firstMove)) break
      if (firstMove < 0) firstMove = move
      line.push([x, y])
      x += AROUND[move][0]; y += AROUND[move][1]
      from = (move + 4) % 8
    }
    out.push(line)
  }
  return out
}

/** Douglas-Peucker on a closed line. */
function simplify(line: Point[], tolerance: number): Point[] {
  const farthest = (from: Point) => line.reduce((best, p, i) => {
    const d = Math.hypot(p[0] - from[0], p[1] - from[1])
    return d > best[1] ? [i, d] as [number, number] : best
  }, [0, -1] as [number, number])[0]
  const a = farthest(line[0]), b = farthest(line[a])
  const turned = [...line.slice(a), ...line.slice(0, a)], split = (b - a + line.length) % line.length
  const reduce = (p: Point[]): Point[] => {
    const [x0, y0] = p[0], [x1, y1] = p.at(-1)!, length = Math.hypot(x1 - x0, y1 - y0) || 1
    let worst = tolerance, at = 0
    for (let i = 1; i < p.length - 1; i++) {
      const d = Math.abs((x1 - x0) * (y0 - p[i][1]) - (x0 - p[i][0]) * (y1 - y0)) / length
      if (d > worst) { worst = d; at = i }
    }
    return at ? [...reduce(p.slice(0, at + 1)).slice(0, -1), ...reduce(p.slice(at))] : [p[0], p.at(-1)!]
  }
  return [...reduce(turned.slice(0, split + 1)).slice(0, -1),
    ...reduce([...turned.slice(split), turned[0]]).slice(0, -1)]
}

/** Simplified outline of the largest patch, 0 to 1 on both axes. null if it is tiny. */
export function outline(m: Mask): Point[] | null {
  let best: Point[] = [], size = 0
  for (const line of outlines(m)) {
    const s = polygonArea(line)
    if (s > size) { best = line; size = s }
  }
  if (best.length < 3) return null
  const p = simplify(best, 0.006 * (m.width + m.height))
  if (p.length < 3 || polygonArea(p) < 0.005 * m.width * m.height) return null
  return p.map(([x, y]) => [x / (m.width - 1), y / (m.height - 1)])
}

/** For each shelf, the floor at its foot, nearest shelf first served. null if too small. */
export function floorInFront(shelves: Mask[], reach = REACH.normal): (Point[] | null)[] {
  if (!shelves.length) return []
  const { width: w, height: h } = shelves[0]
  const outside = shelves.map((m) => distances(w, h, (i) => m.data[i] === 1))
  // One floor for all shelves: none of it is visible above the farthest shelf foot.
  let horizon = h
  for (const m of shelves) for (let x = 0; x < w; x++)
    for (let y = h - 1; y >= 0; y--) if (m.data[y * w + x]) { horizon = Math.min(horizon, y); break }
  return shelves.map((m, k) => {
    const inner = depthInside(m), band = new Uint8Array(w * h)
    for (let y = 0; y < h; y++) {
      const depth = (w * (y + 1)) / h // the same distance looks longer near the camera
      for (let x = 0; x < w; x++) {
        const i = y * w + x
        const floor = y >= horizon && outside[k][i] <= reach * depth
          && shelves.every((s, j) => !s.data[i] && (outside[j][i] > outside[k][i] || (j >= k && outside[j][i] === outside[k][i])))
        const edge = m.data[i] === 1 && inner[i] <= REACH_IN * depth && y >= horizon - REACH_IN * depth
        band[i] = floor || edge ? 1 : 0
      }
    }
    return outline(open({ width: w, height: h, data: band }))
  })
}

const centre = (m: Mask) => {
  let s = 0, n = 0
  m.data.forEach((v, i) => { if (v) { s += i % m.width; n++ } })
  return s / n
}
/** Shelves that have floor in front of them, left to right. */
export function usable(shelves: Mask[]): Mask[] {
  const floors = floorInFront(shelves)
  return shelves.filter((_, i) => floors[i]).sort((a, b) => centre(a) - centre(b))
}

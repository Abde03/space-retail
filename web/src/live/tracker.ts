// Browser version of space_retail/tracking.py (ByteTrack with clothing colours) and
// space_retail/stitch.py. tracker.test.ts checks it against Python on the same detections.

export type Box = [x1: number, y1: number, x2: number, y2: number]
export type Detection = { box: Box; score: number; colours: Float64Array; hidden: boolean }
export type Person = { id: number; box: Box; score: number }
export type Row = Person & { frame: number }

const MIN_CONFIDENCE = 0.1, HIGH = 0.25, NEW_TRACK = 0.4, BUFFER = 30
const FIRST_THRESH = 0.9, SECOND_THRESH = 0.5, UNCONFIRMED_THRESH = 0.7, DUPLICATE = 0.15
const COLOUR_WEIGHT = 0.75, USUAL_SIMILARITY = 0.8, CLASH = 0.5, GROW = 0.2, MEMORY = 0.97, REFUSED = 9
const HIDDEN_WEIGHT = 0.05

const sum = (v: Float64Array) => { let s = 0; for (const x of v) s += x; return s }

/** Bhattacharyya coefficient: 1 for identical colours, 0 for none shared. */
function similarity(a: Float64Array, b: Float64Array): number {
  const scale = Math.max(sum(a), 1e-9) * Math.max(sum(b), 1e-9)
  let s = 0
  for (let i = 0; i < a.length; i++) if (a[i] && b[i]) s += Math.sqrt(a[i] * b[i])
  return s / Math.sqrt(scale)
}

export function iou(a: Box, b: Box): number {
  const w = Math.min(a[2], b[2]) - Math.max(a[0], b[0]), h = Math.min(a[3], b[3]) - Math.max(a[1], b[1])
  if (w <= 0 || h <= 0) return 0
  return (w * h) / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - w * h)
}
const grow = ([x1, y1, x2, y2]: Box): Box => {
  const mx = (x2 - x1) * GROW, my = (y2 - y1) * GROW
  return [x1 - mx, y1 - my, x2 + mx, y2 + my]
}

/** Cheapest one-to-one pairs, leaving out those above `thresh`. */
export function assign(cost: number[][], rows: number, cols: number, thresh: number): [number, number][] {
  if (!rows || !cols) return []
  if (rows > cols) {
    const turned = Array.from({ length: cols }, (_, j) => cost.map((r) => r[j]))
    return assign(turned, cols, rows, thresh).map(([a, b]) => [b, a])
  }
  const cap = thresh + 1e-12, at = (i: number, j: number) => Math.min(cost[i - 1][j - 1], cap)
  const u = new Float64Array(rows + 1), v = new Float64Array(cols + 1)
  const match = new Int32Array(cols + 1), way = new Int32Array(cols + 1)
  for (let i = 1; i <= rows; i++) {
    match[0] = i
    let j0 = 0
    const least = new Float64Array(cols + 1).fill(Infinity), used = new Uint8Array(cols + 1)
    do {
      used[j0] = 1
      const i0 = match[j0]
      let delta = Infinity, j1 = 0
      for (let j = 1; j <= cols; j++) if (!used[j]) {
        const c = at(i0, j) - u[i0] - v[j]
        if (c < least[j]) { least[j] = c; way[j] = j0 }
        if (least[j] < delta) { delta = least[j]; j1 = j }
      }
      for (let j = 0; j <= cols; j++)
        if (used[j]) { u[match[j]] += delta; v[j] -= delta } else least[j] -= delta
      j0 = j1
    } while (match[j0])
    do { const j1 = way[j0]; match[j0] = match[j1]; j0 = j1 } while (j0)
  }
  const pairs: [number, number][] = []
  for (let j = 1; j <= cols; j++)
    if (match[j] && cost[match[j] - 1][j - 1] <= thresh) pairs.push([match[j] - 1, j - 1])
  return pairs.sort((a, b) => a[0] - b[0])
}

/** One axis of the Kalman filter: value, speed and their covariance. The four axes
 * (centre x, centre y, width / height, height) never influence one another. */
type Axis = { x: number; v: number; xx: number; xv: number; vv: number }

class Track {
  id = 0
  axes: Axis[]
  state: 'tracked' | 'lost' | 'removed' = 'tracked'
  confirmed: boolean
  start: number
  seen: number
  detection: Detection

  constructor(d: Detection, frame: number) {
    const m = measure(d.box), h = m[3]
    this.axes = m.map((x, i) => ({
      x, v: 0, xv: 0,
      xx: (i === 2 ? 1e-2 : h / 10) ** 2,
      vv: (i === 2 ? 1e-5 : h / 16) ** 2,
    }))
    this.detection = d
    this.confirmed = frame === 1
    this.start = this.seen = frame
  }
  predict() {
    const h = this.axes[3].x
    if (this.state !== 'tracked') this.axes[3].v = 0
    this.axes.forEach((a, i) => {
      a.x += a.v
      a.xx += 2 * a.xv + a.vv + (i === 2 ? 1e-2 : h / 20) ** 2
      a.xv += a.vv
      a.vv += (i === 2 ? 1e-5 : h / 160) ** 2
    })
  }
  update(d: Detection, frame: number) {
    const m = measure(d.box), h = this.axes[3].x
    this.axes.forEach((a, i) => {
      const s = a.xx + (i === 2 ? 1e-1 : h / 20) ** 2, gx = a.xx / s, gv = a.xv / s, off = m[i] - a.x
      a.x += gx * off
      a.v += gv * off
      a.vv -= gv * a.xv
      a.xv -= gx * a.xv
      a.xx -= gx * a.xx
    })
    this.detection = d
    this.seen = frame
    this.state = 'tracked'
    this.confirmed = true
  }
  get box(): Box {
    const [cx, cy, ratio, h] = this.axes.map((a) => a.x), w = ratio * h
    return [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]
  }
}
const measure = ([x1, y1, x2, y2]: Box) =>
  [(x1 + x2) / 2, (y1 + y2) / 2, (x2 - x1) / (y2 - y1), y2 - y1]

export class ColourTracker {
  /** Whole-track colours, used later to rejoin pieces. */
  readonly appearance = new Map<number, Float64Array>()
  private recent = new Map<number, Float64Array>()
  private tracked: Track[] = []
  private lost: Track[] = []
  private frame = 0
  private ids = 0

  track(detections: Detection[]): Person[] {
    this.frame++
    const valid = detections.filter(({ box: b }) => b[2] > b[0] && b[3] > b[1])
    const strong = valid.filter((d) => d.score >= HIGH)
    const weak = valid.filter((d) => d.score > MIN_CONFIDENCE && d.score < HIGH)
    const unconfirmed = this.tracked.filter((t) => !t.confirmed)
    const pool = [...this.tracked.filter((t) => t.confirmed), ...this.lost]
    pool.forEach((t) => t.predict())
    const active: Track[] = [], found: Track[] = [], lost: Track[] = [], removed = new Set<Track>()

    const pair = (tracks: Track[], candidates: Detection[], thresh: number) => {
      const pairs = assign(this.distances(tracks, candidates), tracks.length, candidates.length, thresh)
      for (const [i, j] of pairs) {
        (tracks[i].state === 'tracked' ? active : found).push(tracks[i])
        tracks[i].update(candidates[j], this.frame)
      }
      return {
        tracks: tracks.filter((_, i) => !pairs.some((p) => p[0] === i)),
        detections: candidates.filter((_, j) => !pairs.some((p) => p[1] === j)),
      }
    }
    const first = pair(pool, strong, FIRST_THRESH)
    const second = pair(first.tracks.filter((t) => t.state === 'tracked'), weak, SECOND_THRESH)
    for (const t of second.tracks) { t.state = 'lost'; lost.push(t) }
    const third = pair(unconfirmed, first.detections, UNCONFIRMED_THRESH)
    for (const t of third.tracks) { t.state = 'removed'; removed.add(t) }

    // A new person standing on a lost one: the colours already refused that match.
    this.lost = this.lost.filter((t) => t.state !== 'lost'
      || !third.detections.some((d) => 1 - iou(t.box, d.box) < DUPLICATE))
    for (const d of third.detections) if (d.score >= NEW_TRACK) {
      const t = new Track(d, this.frame)
      t.id = ++this.ids
      active.push(t)
    }
    for (const t of this.lost)
      if (t.state === 'lost' && this.frame - t.seen > BUFFER) { t.state = 'removed'; removed.add(t) }

    this.tracked = [...new Set([...this.tracked.filter((t) => t.state === 'tracked'), ...active, ...found])]
    const now = new Set(this.tracked)
    this.lost = [...this.lost.filter((t) => !now.has(t)), ...lost].filter((t) => !removed.has(t))
    this.dropDuplicates()

    return this.tracked.filter((t) => t.confirmed).map((t) => {
      const { colours, hidden, score } = t.detection, weight = hidden ? HIDDEN_WEIGHT : 1
      const total = this.appearance.get(t.id) ?? new Float64Array(colours.length)
      const recent = this.recent.get(t.id) ?? new Float64Array(colours.length)
      for (let i = 0; i < colours.length; i++) {
        total[i] += weight * colours[i]
        recent[i] = recent[i] * MEMORY + weight * colours[i]
      }
      this.appearance.set(t.id, total)
      this.recent.set(t.id, recent)
      return { id: t.id, box: t.box, score }
    })
  }

  private distances(tracks: Track[], detections: Detection[]): number[][] {
    const wide = detections.map((d) => grow(d.box))
    return tracks.map((t) => {
      const box = grow(t.box), seen = this.recent.get(t.id), enough = !!seen && sum(seen) > 0.5
      return detections.map((d, j) => {
        const apart = 1 - iou(box, wide[j])
        if (apart >= 0.999) return REFUSED
        // A torso behind someone else shows that other person's clothes: ignore it.
        if (!enough || d.hidden) return apart
        const alike = similarity(seen, d.colours)
        return alike < CLASH ? REFUSED : apart + COLOUR_WEIGHT * (USUAL_SIMILARITY - alike)
      })
    })
  }

  private dropDuplicates() {
    const a = new Set<Track>(), b = new Set<Track>()
    for (const p of this.tracked) for (const q of this.lost)
      if (1 - iou(p.box, q.box) < DUPLICATE) {
        if (p.seen - p.start > q.seen - q.start) b.add(q)
        else a.add(p)
      }
    this.tracked = this.tracked.filter((t) => !a.has(t))
    this.lost = this.lost.filter((t) => !b.has(t))
  }
}

const MAX_GAP_S = 30, MAX_OVERLAP_S = 0.5, MIN_SIMILARITY = 0.75, SHORT_GAP_S = 5
const LONG_GAP_EXTRA = 0.1, FAR_EXTRA = 0.05, MAX_REACH = 5, ROUNDS = 5

function byTrack(rows: Row[]): Map<number, Row[]> {
  const out = new Map<number, Row[]>()
  for (const r of rows) {
    const list = out.get(r.id)
    if (list) list.push(r)
    else out.set(r.id, [r])
  }
  for (const list of out.values()) list.sort((a, b) => a.frame - b.frame)
  return out
}
const middle = (values: number[]) => {
  const v = values.sort((a, b) => a - b), m = v.length >> 1
  return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2
}

/** Pairs [margin above the required similarity, earlier, later], best first. */
function candidates(rows: Row[], dt: number, total: Map<number, Float64Array>) {
  const pieces = [...byTrack(rows)].filter(([id]) => total.has(id)).map(([id, list]) => {
    // Heads stay visible above shelves and other people; feet often do not.
    const head = ({ box: b }: Row) => [(b[0] + b[2]) / 2, b[1]]
    return {
      id, start: list[0].frame * dt, end: list.at(-1)!.frame * dt, from: head(list[0]), to: head(list.at(-1)!),
      height: middle(list.map((r) => r.box[3] - r.box[1])),
    }
  })
  const out: [number, number, number][] = []
  for (const a of pieces) for (const b of pieces) {
    const gap = b.start - a.end
    if (a === b || b.end <= a.end || gap < -MAX_OVERLAP_S || gap > MAX_GAP_S) continue
    const away = Math.hypot(a.to[0] - b.from[0], a.to[1] - b.from[1]) / Math.max(a.height, b.height)
    if (away > Math.min(MAX_REACH, 0.75 + 0.75 * Math.max(gap, 0))) continue
    const needed = MIN_SIMILARITY + FAR_EXTRA * Math.max(0, away - 1)
      + (LONG_GAP_EXTRA * Math.max(0, gap - SHORT_GAP_S)) / (MAX_GAP_S - SHORT_GAP_S)
    const alike = similarity(total.get(a.id)!, total.get(b.id)!)
    if (alike >= needed) out.push([alike - needed, a.id, b.id])
  }
  return out.sort((x, y) => y[0] - x[0] || y[1] - x[1] || y[2] - x[2])
}

/** Give the pieces of one person the number of the first piece. */
export function stitch(rows: Row[], dt: number, appearance: Map<number, Float64Array>): Row[] {
  let out = rows, total = new Map(appearance)
  for (let round = 0; round < ROUNDS; round++) {
    const after = new Set<number>(), before = new Map<number, number>()
    for (const [, a, b] of candidates(out, dt, total))
      if (!after.has(a) && !before.has(b)) { after.add(a); before.set(b, a) }
    if (!before.size) break
    const first = (id: number) => { while (before.has(id)) id = before.get(id)!; return id }
    const joined = new Map<number, Float64Array>()
    for (const [id, colours] of total) {
      const old = joined.get(first(id))
      joined.set(first(id), old ? old.map((v, i) => v + colours[i]) : colours)
    }
    total = joined
    // During a short overlap both pieces exist in one frame: keep the surer box.
    const best = new Map<string, Row>()
    for (const r of out) {
      const id = first(r.id), key = `${r.frame}/${id}`, old = best.get(key)
      if (!old || r.score > old.score) best.set(key, { ...r, id })
    }
    out = [...best.values()]
  }
  return out.sort((a, b) => a.frame - b.frame || a.id - b.id)
}

/** Remove flickering detections that never became a real trajectory. */
export function dropShort(rows: Row[], dt: number, minS = 1): Row[] {
  const kept = new Set([...byTrack(rows)]
    .filter(([, list]) => (list.at(-1)!.frame - list[0].frame) * dt >= minS - 1e-6).map(([id]) => id))
  return rows.filter((r) => kept.has(r.id))
}

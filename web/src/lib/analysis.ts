// Browser version of space_retail/analytics.py and the rules of space_retail/insights.py that
// a clip without trusted actions can trigger. analysis.test.ts checks it against Python.

export type Text = { en: string; fr: string }
export type Point = [number, number]
export type ZoneKind = 'shelf' | 'entrance' | 'checkout' | 'staff'
export type Zone = { id: string; name: Text; kind: ZoneKind; polygon: Point[] }
/** One analysed frame of one person: time, foot point (x, y), box left, top, right. Pixels. */
export type Sample = { t: number; x: number; y: number; x1: number; y1: number; x2: number }
export type Track = { id: number; samples: Sample[] }
export type Gesture = { track: number; start: number; end: number; zone: string }
export type Clip = {
  id: string; width: number; height: number; duration: number; dt: number
  zones: Zone[]; tracks: Track[]; gestures: Gesture[]
}
type RawClip = Omit<Clip, 'tracks'> & { tracks: { id: number; samples: number[] }[] }

export type Visit = { track: number; zone: string; start: number; end: number; dwell: number }
export type ZoneStats = {
  zone: Zone; visitors: number; visitShare: number; stoppers: number; stopRate: number
  medianStop: number; totalDwell: number
}
export type Level = 'low' | 'average' | 'high'
export type Profile = { traffic: Level; stops: Level | null }
export type Insight =
  | { kind: 'cold'; zone: Zone; visitors: number; median: number }
  | { kind: 'passBy'; zone: Zone; visitors: number; stopRate: number; median: number }
export type Analysis = {
  people: number; staff: number; visited: number; stopped: number
  visits: Visit[]; stops: Visit[]; zones: ZoneStats[]; transitions: number[][]
  profiles: Profile[] | null; insights: Insight[]
}

const STAFF_SHARE = 0.5
const MIN_SAMPLE = 10
const MIN_SHELVES = 3
const GAP = 0.2
const Z = 1.64
const BRIDGE_S = 1.0
const MIN_DWELL_S = 0.5

export function parseClip(raw: RawClip): Clip {
  return {
    ...raw,
    tracks: raw.tracks.map(({ id, samples: s }) => ({
      id,
      samples: Array.from({ length: s.length / 6 }, (_, i) => {
        const [k, x, y, x1, y1, x2] = s.slice(i * 6, i * 6 + 6)
        return { t: k * raw.dt, x, y, x1, y1, x2 }
      }),
    })),
  }
}

/** Inside or on the outline, as cv2.fillPoly paints it. */
function contains(polygon: Point[], x: number, y: number): boolean {
  let inside = false
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const [xi, yi] = polygon[i], [xj, yj] = polygon[j]
    const dx = xj - xi, dy = yj - yi
    // Pixels of the outline: at most half a pixel off along the edge's minor axis.
    const onEdge = Math.abs(dx) >= Math.abs(dy)
      ? dx !== 0 && x >= Math.min(xi, xj) && x <= Math.max(xi, xj) && Math.abs(yi + ((x - xi) * dy) / dx - y) <= 0.5
      : y >= Math.min(yi, yj) && y <= Math.max(yi, yj) && Math.abs(xi + ((y - yi) * dx) / dy - x) <= 0.5
    if (onEdge) return true
    if (yi > y !== yj > y && x < (dx * (y - yi)) / dy + xi) inside = !inside
  }
  return inside
}

function median(values: number[]): number {
  if (!values.length) return 0
  const v = [...values].sort((a, b) => a - b), m = v.length >> 1
  return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2
}

/** The share count / total against a reference, beyond the 90 % margin of error. */
export function level(count: number, total: number, reference: number): Level {
  if (!total) return 'average'
  const share = count / total
  const spread = Math.max(share * (1 - share), reference * (1 - reference))
  const gap = Math.max(GAP * reference, Z * Math.sqrt(spread / total))
  return share <= reference - gap ? 'low' : share >= reference + gap ? 'high' : 'average'
}

const distinct = (visits: Visit[]) => new Set(visits.map((v) => v.track))

export function analyse(clip: Clip, zones: Zone[] = clip.zones, stopS = 3): Analysis {
  const { width, height, dt } = clip
  const outlines = zones.map((z) =>
    z.polygon.map(([x, y]): Point => [Math.round(x * width), Math.round(y * height)]))
  const locate = (s: Sample) => {
    for (let i = zones.length - 1; i >= 0; i--) if (contains(outlines[i], s.x, s.y)) return i
    return -1 // the last drawn zone wins where two overlap
  }
  const visits: Visit[] = []
  let people = 0, staff = 0
  for (const track of clip.tracks) {
    const at = track.samples.map(locate)
    const inStaff = at.filter((i) => i >= 0 && zones[i].kind === 'staff').length
    if (inStaff > 0 && inStaff / at.length >= STAFF_SHARE) { staff++; continue }
    people++
    const open = new Map<number, Visit>()
    const found: Visit[] = []
    track.samples.forEach((s, k) => {
      const i = at[k]
      if (i < 0) return
      const current = open.get(i)
      if (current && s.t - (current.end - dt) <= BRIDGE_S + dt) current.end = s.t + dt
      else {
        const visit = { track: track.id, zone: zones[i].id, start: s.t, end: s.t + dt, dwell: 0 }
        open.set(i, visit)
        found.push(visit)
      }
    })
    for (const v of found) {
      v.dwell = v.end - v.start
      if (v.dwell >= MIN_DWELL_S) visits.push(v)
    }
  }
  const stops = visits.filter((v) => v.dwell >= stopS)
  const shelves = zones.filter((z) => z.kind === 'shelf')
  const isShelf = new Set(shelves.map((z) => z.id))
  const stats = shelves.map((zone): ZoneStats => {
    const v = visits.filter((x) => x.zone === zone.id), s = stops.filter((x) => x.zone === zone.id)
    const visitors = distinct(v).size, stoppers = distinct(s).size
    return {
      zone, visitors, stoppers,
      visitShare: people ? visitors / people : 0,
      stopRate: visitors ? stoppers / visitors : 0,
      medianStop: median(s.map((x) => x.dwell)),
      totalDwell: v.reduce((sum, x) => sum + x.dwell, 0),
    }
  })

  const order = new Map(shelves.map((z, i) => [z.id, i]))
  const transitions = shelves.map(() => shelves.map(() => 0))
  const paths = new Map<number, number[]>()
  for (const s of stops.filter((x) => isShelf.has(x.zone)).sort((a, b) => a.start - b.start)) {
    const path = paths.get(s.track) ?? []
    const i = order.get(s.zone)!
    if (path.at(-1) !== i) path.push(i)
    paths.set(s.track, path)
  }
  for (const path of paths.values())
    for (let i = 1; i < path.length; i++) transitions[path[i - 1]][path[i]]++

  return {
    people, staff, visits, stops, zones: stats, transitions,
    visited: distinct(visits.filter((v) => isShelf.has(v.zone))).size,
    stopped: distinct(stops.filter((v) => isShelf.has(v.zone))).size,
    ...judge(stats, people),
  }
}

function judge(z: ZoneStats[], people: number): Pick<Analysis, 'profiles' | 'insights'> {
  if (people < MIN_SAMPLE || z.length < 2) return { profiles: null, insights: [] }
  const share = median(z.map((r) => r.visitShare))
  const busy = z.filter((r) => r.visitors >= MIN_SAMPLE)
  const stopRate = median(busy.map((r) => r.stopRate))
  const visitors = median(z.map((r) => r.visitors))
  const insights: Insight[] = []
  const cold = z.reduce((a, b) => (b.visitors < a.visitors ? b : a))
  if (cold.visitors < 0.6 * visitors && level(cold.visitors, people, share) === 'low')
    insights.push({ kind: 'cold', zone: cold.zone, visitors: cold.visitors, median: visitors })
  for (const r of busy)
    if (r.visitors >= visitors && r.stopRate < 0.7 * stopRate
      && level(r.stoppers, r.visitors, stopRate) === 'low')
      insights.push({ kind: 'passBy', zone: r.zone, visitors: r.visitors, stopRate: r.stopRate, median: stopRate })
  const profiles = z.length < MIN_SHELVES ? null : z.map((r): Profile => ({
    traffic: level(r.visitors, people, share),
    stops: r.visitors < MIN_SAMPLE ? null : level(r.stoppers, r.visitors, stopRate),
  }))
  return { profiles, insights }
}

/** Average number of people present in each time slice. */
export function occupancy(clip: Clip, bins = 90): number[] {
  const out = new Array<number>(bins).fill(0)
  for (const track of clip.tracks)
    for (const s of track.samples)
      out[Math.min(bins - 1, Math.floor((s.t / clip.duration) * bins))] += (clip.dt * bins) / clip.duration
  return out
}

/** Time spent per floor cell, smoothed, scaled so the maximum is 1. */
export function heatmap(clip: Clip, cols = 160): { cols: number; rows: number; cells: Float32Array } {
  const rows = Math.round((cols * clip.height) / clip.width)
  let cells = new Float32Array(cols * rows)
  for (const track of clip.tracks)
    for (const s of track.samples) {
      const x = Math.min(cols - 1, Math.floor((s.x / clip.width) * cols))
      const y = Math.min(rows - 1, Math.floor((s.y / clip.height) * rows))
      cells[y * cols + x] += 1
    }
  const sigma = cols * 0.018, r = Math.ceil(sigma * 3)
  const kernel = Array.from({ length: 2 * r + 1 }, (_, i) => Math.exp(-((i - r) ** 2) / (2 * sigma ** 2)))
  for (const [step, size] of [[1, cols], [cols, rows]] as const) {
    const next = new Float32Array(cells.length)
    for (let i = 0; i < cells.length; i++) {
      const at = step === 1 ? i % cols : Math.floor(i / cols)
      let sum = 0
      for (let k = -r; k <= r; k++) if (at + k >= 0 && at + k < size) sum += cells[i + k * step] * kernel[k + r]
      next[i] = sum
    }
    cells = next
  }
  const max = cells.reduce((a, b) => Math.max(a, b), 0) || 1
  return { cols, rows, cells: cells.map((v) => v / max) }
}

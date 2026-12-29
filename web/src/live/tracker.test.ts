import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { assign, ColourTracker, dropShort, stitch, type Box, type Row } from './tracker'

type Reference = {
  dt: number; tracked: number[][]; final: number[][]
  frames: { b: number[]; h: number; c: Record<string, number> }[][]
}
const folder = process.env.LIVE_REFERENCE ?? 'src/live/reference'

describe.each(['supermarket', 'tableware'])('%s matches Python', (clip) => {
  const ref: Reference = JSON.parse(readFileSync(`${folder}/${clip}.tracks.json`, 'utf8'))
  const tracker = new ColourTracker()
  const rows: Row[] = ref.frames.flatMap((detections, frame) => tracker.track(detections.map((d) => {
    const colours = new Float64Array(192)
    for (const [i, v] of Object.entries(d.c)) colours[Number(i)] = v
    return { box: d.b.slice(0, 4) as Box, score: d.b[4], colours, hidden: !!d.h }
  })).map((p) => ({ ...p, frame })))
  const same = (got: Row[], want: number[][]) => {
    const key = (r: number[]) => r[0] * 1e4 + r[1]
    const mine = got.map((r) => [r.frame, r.id, ...r.box]).sort((a, b) => key(a) - key(b))
    const theirs = [...want].sort((a, b) => key(a) - key(b))
    expect(mine.map((r) => r.slice(0, 2))).toEqual(theirs.map((r) => r.slice(0, 2)))
    const worst = Math.max(...mine.flatMap((r, i) => r.slice(2).map((v, k) => Math.abs(v - theirs[i][k + 2]))))
    expect(worst).toBeLessThan(0.3)
  }
  it('follows the same people, frame by frame', () => same(rows, ref.tracked))
  it('rejoins the same pieces', () => same(dropShort(stitch(rows, ref.dt, tracker.appearance), ref.dt), ref.final))
})

it('finds the cheapest pairs and leaves out expensive ones', () => {
  const cost = [[4, 1, 3], [2, 0, 5], [3, 2, 2]]
  expect(assign(cost, 3, 3, 9)).toEqual([[0, 1], [1, 0], [2, 2]])
  expect(assign([[0.2, 0.9], [0.1, 0.95], [0.5, 0.3]], 3, 2, 0.4)).toEqual([[1, 0], [2, 1]])
  expect(assign([[5]], 1, 1, 0.9)).toEqual([])
})

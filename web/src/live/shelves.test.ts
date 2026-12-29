import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import type { Point } from '../lib/analysis'
import { inside } from '../components/demo/scene'
import { distinct, floorInFront, outline, usable, WORK_WIDTH, type Mask } from './shelves'

type Reference = Record<string, {
  height: number; masks: number[][]; outlines: Point[][]; floors: Record<string, (Point[] | null)[]>
}>
const ref: Reference = JSON.parse(readFileSync('src/live/reference/shelves.json', 'utf8'))

/** Share of the two areas that both polygons cover. */
function agreement(a: Point[], b: Point[]) {
  let both = 0, either = 0
  for (let y = 0.0025; y < 1; y += 0.005) for (let x = 0.0025; x < 1; x += 0.005) {
    const p = inside(a, x, y), q = inside(b, x, y)
    if (p && q) both++
    if (p || q) either++
  }
  return both / either
}

describe.each(Object.keys(ref))('%s matches Python', (clip) => {
  const { height, masks, outlines, floors } = ref[clip]
  const shelves = masks.map((runs): Mask => {
    const data = new Uint8Array(WORK_WIDTH * height)
    let at = 0
    runs.forEach((n, i) => { if (i % 2) data.fill(1, at, at + n); at += n })
    return { width: WORK_WIDTH, height, data }
  })
  it('outlines the same shelves', () => shelves.forEach((m, i) =>
    expect(agreement(outline(m)!, outlines[i])).toBeGreaterThan(0.9)))
  it.each(Object.keys(floors))('draws the same floor, reach %s', (reach) => {
    floorInFront(shelves, Number(reach)).forEach((got, i) => {
      const want = floors[reach][i]
      expect(!got).toBe(!want)
      // Thin zones differ more: outlines are simplified from another starting point.
      if (got && want) expect(agreement(got, want)).toBeGreaterThan(reach === '0.1' ? 0.85 : 0.9)
    })
  })
  it('keeps each shelf once, left to right', () => {
    expect(distinct([...shelves, ...shelves])).toHaveLength(shelves.length)
    expect(usable(shelves)).toHaveLength(floors['0.22'].filter(Boolean).length)
  })
})

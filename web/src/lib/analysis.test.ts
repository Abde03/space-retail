import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { analyse, parseClip, type Zone } from './analysis'
import expected from './expected.json'

const load = (id: string) => parseClip(JSON.parse(readFileSync(`public/data/${id}.json`, 'utf8')))

describe.each(Object.keys(expected) as (keyof typeof expected)[])('%s matches Python', (id) => {
  const want = expected[id], got = analyse(load(id))

  it('counts the same people, visitors and stops', () => {
    expect([got.people, got.visited, got.stopped]).toEqual(want.funnel)
    expect(got.zones.map((z) => [z.zone.id, z.visitors, z.stoppers]))
      .toEqual(want.zones.map((z) => [z.zone_id, z.visitors, z.stoppers]))
  })
  it('measures the same times', () => {
    got.zones.forEach((z, i) => {
      expect(z.medianStop).toBeCloseTo(want.zones[i].median_stop, 1)
      expect(z.totalDwell).toBeCloseTo(want.zones[i].total_dwell, 1)
    })
  })
  it('finds the same moves and advice', () => {
    expect(got.transitions).toEqual(want.transitions)
    expect(got.insights).toHaveLength(want.insights.length)
    expect(got.profiles?.length ?? 0).toBe(want.profiles.length)
  })
})

describe('zones drawn by the visitor', () => {
  const clip = load('supermarket')
  const square = (kind: Zone['kind']): Zone => ({
    id: 'mine', kind, name: { en: 'Mine', fr: 'Moi' }, polygon: [[0, 0], [1, 0], [1, 1], [0, 1]],
  })

  it('takes over the zones it covers', () => {
    const a = analyse(clip, [...clip.zones, square('shelf')])
    expect(a.zones.at(-1)!.visitors).toBe(40)
    expect(a.zones.slice(0, -1).every((z) => z.visitors === 0)).toBe(true)
  })
  it('excludes everyone when it is a staff zone', () => {
    const a = analyse(clip, [...clip.zones, square('staff')])
    expect([a.people, a.staff]).toEqual([0, 40])
  })
  it('a longer stop threshold never adds stops', () => {
    expect(analyse(clip, clip.zones, 6).stopped).toBeLessThan(analyse(clip, clip.zones, 3).stopped)
  })
})

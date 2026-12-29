import { useEffect, useState } from 'react'
import { parseClip, type Clip, type Text } from './analysis'

export type ClipId = 'supermarket' | 'tableware'
export const CLIPS: { id: ClipId; name: Text }[] = [
  { id: 'supermarket', name: { en: 'Supermarket', fr: 'Supermarché' } },
  { id: 'tableware', name: { en: 'Tableware aisle', fr: 'Rayon vaisselle' } },
]
/** Address of a file in public/, valid in a sub-folder too. */
export const asset = (path: string) => import.meta.env.BASE_URL + path

const cache = new Map<ClipId, Promise<Clip>>()
export function loadClip(id: ClipId): Promise<Clip> {
  let clip = cache.get(id)
  if (!clip) {
    clip = fetch(asset(`data/${id}.json`)).then((r) => {
      if (!r.ok) throw new Error(`${id}: HTTP ${r.status}`)
      return r.json()
    }).then(parseClip)
    clip.catch(() => cache.delete(id)) // a later visit can try again
    cache.set(id, clip)
  }
  return clip
}

/** null while loading; `failed` if the data could not be read. */
export function useClip(id: ClipId): { clip: Clip | null; failed: boolean } {
  const [state, setState] = useState<{ id: ClipId; clip: Clip | null; failed: boolean }>({ id, clip: null, failed: false })
  useEffect(() => {
    let current = true
    loadClip(id).then(
      (clip) => current && setState({ id, clip, failed: false }),
      () => current && setState({ id, clip: null, failed: true }))
    return () => { current = false }
  }, [id])
  return state.id === id ? state : { clip: null, failed: false }
}

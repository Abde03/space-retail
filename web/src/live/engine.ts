// The page's side of worker.ts, and the reading of the video.
import type { Clip, Track, Zone } from '../lib/analysis'
import { asset } from '../lib/clips'
import type { Model, Replies, Reply, Request } from './worker'
import type { Person, Row } from './tracker'

export const DT = 1 / 8 // seconds between analysed images, like the Python app
const MAX_WAITING = 3 // images read ahead of the analysis

type Waiting = { done: (v: never) => void; fail: (e: Error) => void; progress?: (share: number) => void }
let worker: Worker | null = null
let next = 0
const waiting = new Map<number, Waiting>()

function ask<T extends Request['type']>(request: Extract<Request, { type: T }>, transfer: Transferable[] = [],
  progress?: (share: number) => void): Promise<Replies[T]> {
  if (!worker) {
    worker = new Worker(new URL('./worker.ts', import.meta.url), { type: 'module' })
    worker.onmessage = ({ data }: MessageEvent<Reply>) => {
      const w = waiting.get(data.id)
      if (!w) return
      if ('progress' in data) return w.progress?.(data.progress)
      waiting.delete(data.id)
      if ('error' in data) w.fail(new Error(data.error))
      else w.done(data.ok as never)
    }
    worker.onerror = (e) => stop(new Error(e.message || 'The analysis stopped'))
  }
  const id = next++
  return new Promise((done, fail) => {
    waiting.set(id, { done, fail, progress })
    worker!.postMessage({ id, request }, transfer)
  })
}

/** Ends everything in progress and frees the memory. */
export function stop(reason: Error = new DOMException('Stopped', 'AbortError')) {
  worker?.terminate()
  worker = null
  for (const w of waiting.values()) w.fail(reason)
  waiting.clear()
}

export const supported = () => typeof Worker !== 'undefined' && typeof OffscreenCanvas !== 'undefined'
  && typeof WebAssembly !== 'undefined' && 'requestVideoFrameCallback' in HTMLVideoElement.prototype

export const load = (model: Model, progress?: (share: number) => void) =>
  ask({ type: 'load', model, url: new URL(asset(`models/${model}.onnx`), document.baseURI).href }, [], progress)

function event(target: EventTarget, name: string, signal?: AbortSignal): Promise<void> {
  return new Promise((done, fail) => {
    const options = { once: true, signal }
    target.addEventListener(name, () => done(), options)
    target.addEventListener('error', () => fail(new Error('video')), options)
    signal?.addEventListener('abort', () => fail(new DOMException('Stopped', 'AbortError')), { once: true })
  })
}

export async function seek(video: HTMLVideoElement, time: number) {
  if (Math.abs(video.currentTime - time) < 0.001 && !video.seeking) return
  const done = event(video, 'seeked')
  video.currentTime = time
  await done
}

/** Shelf outlines, from three images spread over the first `seconds`. */
export async function findShelves(video: HTMLVideoElement, seconds: number) {
  const images: ImageBitmap[] = []
  for (let i = 0; i < 3; i++) {
    await seek(video, (seconds * i) / 3)
    images.push(await createImageBitmap(video))
  }
  await seek(video, 0)
  return (await ask({ type: 'shelves', images }, images)).masks
}

export type Live = { image: ImageBitmap; people: Person[]; time: number }

/** Play `seconds` of the video from `start` and analyse it on the way. The video waits when
 * the analysis falls behind. */
export async function analyseVideo(video: HTMLVideoElement, start: number, seconds: number, zones: Zone[], signal: AbortSignal,
  show: (live: Live) => void): Promise<{ clip: Clip; size: number }> {
  const width = video.videoWidth, height = video.videoHeight
  const { ms, size } = await ask({ type: 'start', width, height })
  signal.throwIfAborted()
  await seek(video, start)
  // Slower than real time: play slowly instead of stopping at every step.
  video.playbackRate = Math.max(0.1, Math.min(1, (DT * 1000) / (ms * 1.3)))
  const last = Math.floor(seconds / DT + 1e-6) - 1
  let sent = -1, open = 0, ended = false
  await new Promise<void>((done, fail) => {
    const settle = () => { if (ended && !open) done() }
    const finish = () => { ended = true; video.pause(); settle() }
    const resume = () => {
      if (!ended && open < MAX_WAITING && !document.hidden && !signal.aborted && video.paused)
        video.play().catch(() => {}) // interrupted by a pause: the next image tries again
    }
    const read = async (_: number, { mediaTime }: { mediaTime: number }) => {
      if (ended || signal.aborted) return
      const frame = Math.floor((mediaTime - start) / DT + 1e-6)
      if (frame > last) return finish()
      if (frame > sent) {
        sent = frame
        open++
        if (open >= MAX_WAITING) video.pause()
        createImageBitmap(video)
          .then((image) => ask({ type: 'frame', image, frame }, [image]))
          .then(({ image, people }) => {
            if (signal.aborted) return image.close()
            show({ image, people, time: frame * DT })
            open--
            resume()
            settle()
          }).catch(fail)
      }
      if (frame === last) finish()
      else video.requestVideoFrameCallback(read)
    }
    const visible = () => { if (document.hidden) video.pause(); else resume() }
    document.addEventListener('visibilitychange', visible, { signal })
    video.addEventListener('ended', finish, { once: true, signal })
    video.addEventListener('error', () => fail(new Error('video')), { once: true, signal })
    signal.addEventListener('abort', () => { video.pause(); fail(new DOMException('Stopped', 'AbortError')) }, { once: true })
    video.requestVideoFrameCallback(read)
    video.play().catch(fail)
  })
  video.playbackRate = 1
  const { rows } = await ask({ type: 'finish', dt: DT })
  const duration = (sent + 1) * DT
  return { size, clip: { id: 'live', width, height, duration, dt: DT, zones, gestures: [], tracks: toTracks(rows, width, height) } }
}

export function toTracks(rows: Row[], width: number, height: number): Track[] {
  const tracks = new Map<number, Track>()
  for (const { id, frame, box: [x1, y1, x2, y2] } of rows) {
    const track = tracks.get(id) ?? { id, samples: [] }
    tracks.set(id, track)
    const inside = (v: number, size: number) => Math.max(0, Math.min(size - 1, Math.round(v)))
    track.samples.push({
      t: frame * DT, x: inside((x1 + x2) / 2, width), y: inside(y2, height),
      x1: Math.round(x1), y1: Math.round(y1), x2: Math.round(x2),
    })
  }
  return [...tracks.values()]
}

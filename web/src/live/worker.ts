// Runs the models away from the page, so that it stays responsive.
import * as ort from 'onnxruntime-web/webgpu'
import wasm from 'onnxruntime-web/ort-wasm-simd-threaded.asyncify.wasm?url'
import mjs from 'onnxruntime-web/ort-wasm-simd-threaded.asyncify.mjs?url'
import { ColourTracker, dropShort, stitch, type Person, type Row } from './tracker'
import { fit, people, planes, shelves, type Fit } from './vision'
import { usable, type Mask } from './shelves'

export type Engine = 'webgpu' | 'wasm'
export type Request =
  | { type: 'load'; model: Model; url: string }
  | { type: 'shelves'; images: ImageBitmap[] }
  | { type: 'start'; width: number; height: number }
  | { type: 'frame'; image: ImageBitmap; frame: number }
  | { type: 'finish'; dt: number }
export type Model = 'people' | 'shelves'
export type Replies = {
  load: { engine: Engine }
  shelves: { masks: Mask[] }
  /** Milliseconds per image, and the image size chosen for this computer. */
  start: { ms: number; size: number }
  frame: { people: Person[]; image: ImageBitmap }
  finish: { rows: Row[] }
}
export type Reply = { id: number } & (
  { ok: Replies[Request['type']] } | { error: string } | { progress: number })

const SHARP = 960, NORMAL = 640
const SHARP_LIMIT_MS = 105 // 8 images per second leave 125 ms, part of it for reading the video

ort.env.wasm.wasmPaths = { wasm: new URL(wasm, location.href).href, mjs: new URL(mjs, location.href).href }
ort.env.wasm.numThreads = self.crossOriginIsolated ? Math.min(4, Math.ceil(navigator.hardwareConcurrency / 2)) : 1
ort.env.logLevel = 'error'

let engine: Engine | null = null
const sessions: Partial<Record<Model, Promise<ort.InferenceSession>>> = {}
const canvas = new OffscreenCanvas(32, 32)
const context = canvas.getContext('2d', { willReadFrequently: true })!
let run: { width: number; height: number; fit: Fit; tracker: ColourTracker; rows: Row[] } | null = null
let buffer: Float32Array = new Float32Array(0)

async function chooseEngine(): Promise<Engine> {
  try {
    const adapter = await navigator.gpu?.requestAdapter()
    if (adapter && !adapter.info.isFallbackAdapter) return 'webgpu'
  } catch { /* no usable graphics chip */ }
  return 'wasm'
}

async function download(url: string, progress: (share: number) => void): Promise<Uint8Array> {
  const response = await fetch(url)
  if (!response.ok || !response.body) throw new Error(`HTTP ${response.status}`)
  const total = Number(response.headers.get('content-length')) || 0
  const parts: Uint8Array[] = []
  let size = 0
  for (const reader = response.body.getReader(); ;) {
    const { done, value } = await reader.read()
    if (done) break
    parts.push(value)
    size += value.length
    if (total) progress(Math.min(1, size / total))
  }
  const out = new Uint8Array(size)
  let at = 0
  for (const p of parts) { out.set(p, at); at += p.length }
  return out
}

async function load(model: Model, url: string, progress: (share: number) => void): Promise<Engine> {
  engine ??= await chooseEngine()
  sessions[model] ??= (async () => {
    const bytes = await download(url, progress)
    try {
      return await ort.InferenceSession.create(bytes, { executionProviders: [engine!] })
    } catch (error) {
      if (engine === 'wasm') throw error
      engine = 'wasm'
      return ort.InferenceSession.create(bytes, { executionProviders: ['wasm'] })
    }
  })()
  try {
    await sessions[model]
  } catch (error) {
    delete sessions[model] // a second try can download it again
    throw error
  }
  return engine
}

function pixels(image: ImageBitmap, f: Fit): ImageData {
  if (canvas.width !== f.W || canvas.height !== f.H) { canvas.width = f.W; canvas.height = f.H }
  context.fillStyle = 'rgb(114,114,114)'
  context.fillRect(0, 0, f.W, f.H)
  context.imageSmoothingQuality = 'medium'
  context.drawImage(image, f.left, f.top, f.w, f.h)
  return context.getImageData(0, 0, f.W, f.H)
}

async function infer(model: Model, input: Float32Array, f: Fit) {
  const session = await sessions[model]
  if (!session) throw new Error(`${model} is not loaded`)
  const out = await session.run({ [session.inputNames[0]]: new ort.Tensor('float32', input, [1, 3, f.H, f.W]) })
  return Promise.all(session.outputNames.map(async (name) =>
    ({ data: await out[name].getData() as Float32Array, dims: out[name].dims })))
}

/** Typical time for one image: the first runs also prepare the graphics chip. */
async function measure(f: Fit): Promise<number> {
  buffer = new Float32Array(3 * f.W * f.H).fill(0.45)
  const times: number[] = []
  for (let i = 0; i < 4; i++) {
    const from = performance.now()
    await infer('people', buffer, f)
    if (i) times.push(performance.now() - from)
  }
  return times.sort((a, b) => a - b)[1]
}

async function answer(r: Request, progress: (share: number) => void): Promise<Replies[Request['type']]> {
  if (r.type === 'load') return { engine: await load(r.model, r.url, progress) }
  if (r.type === 'shelves') {
    // The image that shows the most shelf area wins: a customer can hide a shelf in another.
    let masks: Mask[] = [], most = 0
    for (const image of r.images) {
      const f = fit(image.width, image.height, NORMAL)
      const [boxes, prototypes] = await infer('shelves', planes(pixels(image, f)), f)
      const found = shelves(boxes, prototypes, f), size = found.reduce((s, m) => s + m.data.reduce((a, v) => a + v, 0), 0)
      if (size > most) { masks = found; most = size }
      image.close()
    }
    return { masks: usable(masks) }
  }
  if (r.type === 'start') {
    let size = engine === 'webgpu' ? SHARP : NORMAL, f = fit(r.width, r.height, size), ms = await measure(f)
    if (size === SHARP && ms > SHARP_LIMIT_MS) {
      size = NORMAL
      f = fit(r.width, r.height, size)
      ms = await measure(f)
    }
    run = { width: r.width, height: r.height, fit: f, tracker: new ColourTracker(), rows: [] }
    return { ms, size }
  }
  if (!run) throw new Error('no analysis in progress')
  if (r.type === 'frame') {
    const image = pixels(r.image, run.fit)
    buffer = planes(image, buffer)
    const [output] = await infer('people', buffer, run.fit)
    const found = run.tracker.track(people(output, image, run.fit, run.width, run.height))
    run.rows.push(...found.map((p) => ({ ...p, frame: r.frame })))
    return { people: found, image: r.image }
  }
  const { rows, tracker } = run
  run = null
  return { rows: dropShort(stitch(rows, r.dt, tracker.appearance), r.dt) }
}

const post = (reply: Reply, transfer: Transferable[] = []) => self.postMessage(reply, { transfer })
let queue: Promise<unknown> = Promise.resolve()
self.onmessage = ({ data }: MessageEvent<{ id: number; request: Request }>) => {
  const { id, request } = data
  queue = queue.then(async () => {
    try {
      const ok = await answer(request, (progress) => post({ id, progress }))
      post({ id, ok }, 'image' in ok ? [ok.image] : [])
    } catch (error) {
      post({ id, error: error instanceof Error ? error.message : String(error) })
    }
  })
}

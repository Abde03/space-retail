import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// "Try it live" uses several processor threads, which browsers allow only with these two
// headers. vercel.json sends the same ones.
const headers = {
  'Cross-Origin-Opener-Policy': 'same-origin',
  'Cross-Origin-Embedder-Policy': 'require-corp',
}

// Relative paths, so the build also works in a sub-folder such as GitHub Pages.
export default defineConfig({
  base: './',
  plugins: [react()],
  resolve: { conditions: ['onnxruntime-web-use-extern-wasm', 'module', 'browser', 'development|production'] },
  optimizeDeps: { exclude: ['onnxruntime-web'] },
  worker: { format: 'es' },
  server: { headers },
  preview: { headers },
})

import { fileURLToPath, URL } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The page reads precomputed JSON from src/data (written by `python3 -m lift demo` and `python3 -m lift eval`),
// so it runs offline with no Python process behind it.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) } },
  server: { watch: { ignored: ['**/data/**', '**/results/**', '**/logs/**', '**/lift/**', '**/tests/**'] } },
})

import react from '@vitejs/plugin-react'
import { build, defineConfig } from 'vite'
import type { Plugin } from 'vite'

// Compiles src/sw.ts to dist/sw.js so the service worker is authored in TypeScript.
function serviceWorker(): Plugin {
  return {
    name: 'shamba-hai-sw',
    apply: 'build',
    async closeBundle() {
      await build({
        configFile: false,
        publicDir: false,
        logLevel: 'warn',
        build: {
          emptyOutDir: false,
          outDir: 'dist',
          lib: { entry: 'src/sw.ts', formats: ['es'], fileName: () => 'sw.js' },
        },
      })
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  devtools: {
    // Remove this `apply` property to enable devtools for build as well
    apply: 'serve',
  },
  server: {
    proxy: {
      '/ask': 'http://localhost:8000',
      '/api': 'http://localhost:8000',
      '/health': 'http://localhost:8000',
      '/api': 'http://localhost:8000',
    },
  },
  plugins: [react(), serviceWorker()],
})

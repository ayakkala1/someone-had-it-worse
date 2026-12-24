import { cpSync, createReadStream, existsSync, rmSync, statSync } from 'node:fs'
import { resolve } from 'node:path'
import tailwind from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

const DATA = resolve(import.meta.dirname, '../data')
const PUBLIC = ['reports', 'indexes', 'lookup', 'live', 'reference/airports.json', 'reference/land.json', 'reference/states.json']

/** Serves ../data at /data in development and copies the public parts into the build. */
function flightData(): Plugin {
  let out = ''
  let building = false
  return {
    name: 'flight-data',
    configResolved(c) {
      out = resolve(c.root, c.build.outDir, 'data')
      building = c.command === 'build' && !process.env.VITEST
    },
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const path = decodeURIComponent((req.url ?? '').split('?')[0])
        const at = path.indexOf('/data/')
        if (at < 0) return next()
        const file = resolve(DATA, path.slice(at + 6))
        if (!file.startsWith(DATA) || !existsSync(file) || !statSync(file).isFile()) {
          res.statusCode = 404
          return res.end('not found')
        }
        res.setHeader('Content-Type', 'application/json')
        createReadStream(file).pipe(res)
      })
    },
    closeBundle() {
      if (!building) return     // Vitest and the dev server also close this hook
      rmSync(out, { recursive: true, force: true })
      for (const p of PUBLIC) if (existsSync(resolve(DATA, p))) cpSync(resolve(DATA, p), resolve(out, p), { recursive: true })
    },
  }
}

export default defineConfig({
  base: process.env.SITE_BASE ?? '/',
  plugins: [react(), tailwind(), flightData()],
  server: { fs: { allow: ['..'] } },
})

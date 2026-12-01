import { Agent } from 'node:http'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Reuse connections to the backend instead of opening a new one per request.
// The dashboard polls several times a second; on Windows each closed
// connection lingers for ~2 minutes, and once thousands pile up on port 8000
// a fraction of new connections are silently dropped (DISCONNECTED flicker,
// simulator ConnectTimeout).
const backendAgent = new Agent({ keepAlive: true, maxSockets: 16 })

export default defineConfig({
  plugins: [
    react(),
    tailwindcss(),
  ],

  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        agent: backendAgent,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },

      '/ws': {
        target: 'ws://127.0.0.1:8000',
        ws: true,
      },
    },
  },
})
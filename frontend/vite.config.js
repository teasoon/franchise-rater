import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Local dev proxies /api to the FastAPI server so no CORS setup is needed.
export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.js',
    globals: true,
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined
          if (
            id.includes('recharts') ||
            id.includes('react-smooth') ||
            id.includes('d3-') ||
            id.includes('victory-vendor')
          ) {
            return 'charts'
          }
          if (id.includes('react') || id.includes('scheduler')) return 'react'
          return undefined
        },
      },
    },
  },
})

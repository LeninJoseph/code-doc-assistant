import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const target = env.BACKEND_URL || 'http://127.0.0.1:8000'
  // The browser calls /api/..., and Vite forwards it to FastAPI, so no CORS setup is needed
  const proxy = {
    '/api': { target, rewrite: (path) => path.replace(/^\/api/, '') },
  }

  return { plugins: [react()], server: { proxy }, preview: { proxy } }
})

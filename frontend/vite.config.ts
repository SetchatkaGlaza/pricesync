import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Сборка кладется прямо в backend/app/web: бэкенд отдает интерфейс сам, отдельный веб-сервер не нужен
export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: { outDir: '../backend/app/web', emptyOutDir: true, chunkSizeWarningLimit: 900 },
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy: { '/api': 'http://127.0.0.1:8000', '/mock': 'http://127.0.0.1:8000' },
  },
})

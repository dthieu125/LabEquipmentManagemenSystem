import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
  },
  preview: {
    port: 4173,
  },
  build: {
    chunkSizeWarningLimit: 500,
    rolldownOptions: {
      output: {
        codeSplitting: {
          maxSize: 450 * 1024,
          minSize: 20 * 1024,
          groups: [
            {
              name: 'antd',
              test: /node_modules[\\/]antd[\\/]/,
              maxSize: 450 * 1024,
            },
            { name: 'vendor', test: /node_modules[\\/]/, maxSize: 450 * 1024 },
          ],
        },
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/test/setup.ts',
    css: true,
  },
})

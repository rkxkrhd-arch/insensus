import { resolve } from 'node:path'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  build: {
    rollupOptions: {
      // v2.html은 dev 서버에서는 바로 열리지만, 멀티 페이지 입력을 명시하지 않으면
      // 프로덕션 빌드(dist/)에는 index.html(V1)만 포함된다.
      input: {
        main: resolve(import.meta.dirname, 'index.html'),
        v2: resolve(import.meta.dirname, 'v2.html'),
      },
    },
  },
})

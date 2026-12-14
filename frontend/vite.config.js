import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  // .env.local 의 API_TARGET 으로 프록시 대상 지정 (기본: 로컬 백엔드)
  const env = loadEnv(mode, process.cwd(), '')
  const target = env.API_TARGET || 'http://127.0.0.1:8000'

  return {
    plugins: [react()],
    server: {
      host: '127.0.0.1',
      // API 요청은 FastAPI 로 전달 (CORS 회피)
      proxy: {
        '/chat': target,
        '/drugs': target,
        '/auth': target,
        '/profile': target,
      },
    },
  }
})

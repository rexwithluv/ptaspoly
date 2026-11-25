import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [sveltekit()],
  server: {
    // in development, proxy the API to the backend (uvicorn on :8000)
    proxy: { '/casina/api': process.env.API_URL ?? 'http://localhost:8000' }
  }
});

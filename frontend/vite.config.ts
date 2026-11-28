import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

// The app's name in one place: PUBLIC_APP_NAME=MiNombre npm run build (default: Casiña)
process.env.PUBLIC_APP_NAME ||= 'Casiña';

export default defineConfig({
  plugins: [sveltekit()],
  server: {
    // in development, proxy the API to the backend (uvicorn on :8000)
    proxy: { '/casina/api': process.env.API_URL ?? 'http://localhost:8000' }
  }
});

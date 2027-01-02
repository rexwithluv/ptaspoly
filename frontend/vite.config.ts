import { sveltekit } from '@sveltejs/kit/vite';
import type { Plugin } from 'vite';
import { defineConfig } from 'vitest/config';

// The app's name in one place: PUBLIC_APP_NAME=MiNombre npm run build (default: PtasPoly)
process.env.PUBLIC_APP_NAME ||= 'PtasPoly';
// The release shown in the footer: PUBLIC_APP_VERSION=v1.2.3 (set by the Docker build)
process.env.PUBLIC_APP_VERSION ||= 'dev';
// Where the source code of this instance is (AGPL-3.0: the footer links to it). Set it if you run a modified copy.
process.env.PUBLIC_SOURCE_URL ||= 'https://github.com/rexwithluv/ptaspoly';
// The address of this instance: only for the card of a shared link (WhatsApp, Telegram...), which needs the picture's full address
process.env.PUBLIC_SITE_URL ||= 'https://ptaspoly.rexwithluv.dev';

/**
 * The browser's code came in 118 files, many of a few lines: the front page asked for 57. The small ones go
 * together (24 to 36 % fewer requests, and it shows about 0.15 s earlier on a slow phone). Not for the server's
 * part of the build, whose files are SvelteKit's own. What is only for the BoyBerry (18+) stays on its own, or it
 * would travel with the icons to every page, the front one included.
 */
const fewerFiles: Plugin = {
  name: 'fewer-files',
  config: (c) => (c.build?.ssr ? {} : { build: { rollupOptions: { output: {
    experimentalMinChunkSize: 40_000,
    manualChunks: (id) => (id.includes('/icons/boyberry-') ? 'boyberry' : undefined)
  } } } })
};

export default defineConfig({
  plugins: [sveltekit(), fewerFiles],
  // the small files travel inside the styles, but not the fonts: the page only takes them from its own address (font-src, in svelte.config.js)
  build: { assetsInlineLimit: (file) => (/\.woff2?$/.test(file) ? false : undefined) },
  // unit tests: npm test (src/**/*.test.ts)
  test: { include: ['src/**/*.test.ts'], environment: 'node' },
  server: {
    // in development, proxy the API to the backend (uvicorn on :8000)
    proxy: { '/api': process.env.API_URL ?? 'http://localhost:8000' }
  }
});

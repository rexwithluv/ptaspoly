import adapter from '@sveltejs/adapter-static';
import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';

// Base path the app is served under (must match PTASPOLY_PUBLIC_URL on the backend).
// the app lives at the root of its subdomain (v2.0); BASE_PATH=/something serves it under a path
const base = process.env.BASE_PATH ?? '';

/** @type {import('@sveltejs/kit').Config} */
export default {
  preprocess: vitePreprocess(),
  // still valid, and in 67 files: they change in a PR of their own (#388)
  compilerOptions: { warningFilter: (w) => !['class_directive_deprecated', 'const_tag_deprecated'].includes(w.code) },
  kit: {
    adapter: adapter({ fallback: 'index.html', strict: false }),
    paths: { base, relative: false },
    serviceWorker: { register: true },
    csp: {
      mode: 'hash',
      directives: {
        'default-src': ['self'],
        'script-src': ['self'],
        'style-src': ['self', 'unsafe-inline'],
        'img-src': ['self', 'data:'],
        'font-src': ['self'],
        'connect-src': ['self'],
        'manifest-src': ['self'],
        'worker-src': ['self'],
        'object-src': ['none'],
        'base-uri': ['self'],
        'form-action': ['self']
      }
    }
  }
};

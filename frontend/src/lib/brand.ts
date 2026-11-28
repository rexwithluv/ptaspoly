import { PUBLIC_APP_NAME } from '$env/static/public';

/**
 * The app's name, set once at build time with PUBLIC_APP_NAME (default in vite.config.ts;
 * the frontend Dockerfile takes it as a build argument). The backend has its own
 * CASINA_APP_NAME for e-mails and push notifications.
 */
export const APP_NAME: string = PUBLIC_APP_NAME || 'Casiña';

import { PUBLIC_APP_NAME, PUBLIC_APP_VERSION } from '$env/static/public';

/**
 * The app's name, set once at build time with PUBLIC_APP_NAME (default in vite.config.ts;
 * the frontend Dockerfile takes it as a build argument). The backend has its own
 * CASINA_APP_NAME for e-mails and push notifications.
 */
export const APP_NAME: string = PUBLIC_APP_NAME || 'PtasPoly';

/** The release this build belongs to: v1.2.3 for releases, sha-xxxxxxx for other builds, dev locally. */
export const APP_VERSION: string = PUBLIC_APP_VERSION || 'dev';

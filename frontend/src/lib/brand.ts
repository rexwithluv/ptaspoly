import { PUBLIC_APP_NAME, PUBLIC_APP_VERSION, PUBLIC_SOURCE_URL } from '$env/static/public';

/**
 * The app's name, set once at build time with PUBLIC_APP_NAME (default in vite.config.ts;
 * the frontend Dockerfile takes it as a build argument). The backend has its own
 * PTASPOLY_APP_NAME for e-mails and push notifications.
 */
export const APP_NAME: string = PUBLIC_APP_NAME || 'PtasPoly';

/** The release this build belongs to: v1.2.3 for releases, sha-xxxxxxx for other builds, dev locally. */
export const APP_VERSION: string = PUBLIC_APP_VERSION || 'dev';

/**
 * The source code of this instance. The code is AGPL-3.0-or-later: whoever plays on a server
 * has the right to its source, so the footer always links here. Change it (PUBLIC_SOURCE_URL)
 * if you run a modified copy.
 */
export const SOURCE_URL: string = PUBLIC_SOURCE_URL || 'https://github.com/rexwithluv/ptaspoly';

import { t } from './i18n/index.svelte';

/** What the administration is asked before each of these, from the list of games and from inside one. */
export const pauseAsk = (name: string) => ({ title: t('admin.pause.title', { name }), body: t('admin.pause.body'), confirm: t('admin.pause') });
export const startAsk = (name: string) => ({ title: t('admin.start.title', { name }), body: t('admin.start.body'), confirm: t('admin.start') });
export const closeAsk = (name: string) => ({ title: t('admin.close.title', { name }), body: t('admin.close.body'), confirm: t('admin.close'), danger: true });

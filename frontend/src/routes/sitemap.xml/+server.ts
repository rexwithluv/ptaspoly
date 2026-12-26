import { PUBLIC_SITE_URL } from '$env/static/public';
import { base } from '$app/paths';
import { sitemap } from '$lib/site';

// A file made when building, with this instance's address
export const prerender = true;
export const GET = () => new Response(sitemap(PUBLIC_SITE_URL + base), { headers: { 'content-type': 'application/xml' } });

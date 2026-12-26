import { PUBLIC_SITE_URL } from '$env/static/public';
import { base } from '$app/paths';
import { robots } from '$lib/site';

// A file made when building, with this instance's address
export const prerender = true;
export const GET = () => new Response(robots(PUBLIC_SITE_URL + base), { headers: { 'content-type': 'text/plain' } });

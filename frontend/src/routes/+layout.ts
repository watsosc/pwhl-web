import { api } from '#lib/api.ts';
import type { Meta } from '#lib/types.ts';
import type { LayoutLoad } from './$types';

// Client-rendered SPA (data is live and polled), so no SSR or prerendering.
export const ssr = false;
export const prerender = false;

// Seasons + teams are needed by several pages' filters; load them once for the whole app.
export const load: LayoutLoad = async ({ fetch }) => {
	const meta = await api<Meta>(fetch, '/api/meta').catch(() => null);
	return { meta };
};

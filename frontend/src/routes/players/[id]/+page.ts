import { error } from '@sveltejs/kit';
import { api, ApiError } from '#lib/api.ts';
import type { Award, PlayerStats, PlayerSummary } from '#lib/types.ts';
import type { PageLoad } from './$types';

export type PlayerTab = 'summary' | 'stats' | 'awards';

export const load: PageLoad = async ({ fetch, params, url }) => {
	const id = Number(params.id);
	const tab = (
		['summary', 'stats', 'awards'].includes(url.searchParams.get('tab') ?? '')
			? url.searchParams.get('tab')
			: 'summary'
	) as PlayerTab;
	const season = url.searchParams.get('season') ?? '';
	try {
		const [summary, awards, stats] = await Promise.all([
			api<PlayerSummary>(fetch, `/api/players/${id}`),
			api<{ awards: Award[] }>(fetch, `/api/players/${id}/awards`),
			tab === 'stats' ? api<PlayerStats>(fetch, `/api/players/${id}/stats`, { season }) : null
		]);
		return { id, tab, season, summary, awards: awards.awards, stats };
	} catch (e) {
		if (e instanceof ApiError && e.status === 404) error(404, 'Player not found');
		throw e;
	}
};

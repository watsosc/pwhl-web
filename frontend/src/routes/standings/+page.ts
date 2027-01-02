import { api } from '#lib/api.ts';
import type { StandingsResponse } from '#lib/types.ts';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, url }) => {
	const season = url.searchParams.get('season') ?? '';
	const standings = await api<StandingsResponse>(fetch, '/api/standings', { season });
	return { season, standings };
};

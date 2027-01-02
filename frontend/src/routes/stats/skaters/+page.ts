import { api } from '#lib/api.ts';
import { apiParams, readFilters } from '#lib/stats.ts';
import type { SkaterStatRow, StatsPage } from '#lib/types.ts';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, url }) => {
	const filters = readFilters(url.searchParams);
	const result = await api<StatsPage<SkaterStatRow>>(
		fetch,
		'/api/stats/skaters',
		apiParams('skaters', filters),
		{
			withTz: true
		}
	);
	return { filters, result };
};

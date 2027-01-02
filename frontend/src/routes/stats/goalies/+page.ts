import { api } from '#lib/api.ts';
import { apiParams, readFilters } from '#lib/stats.ts';
import type { GoalieStatRow, StatsPage } from '#lib/types.ts';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, url }) => {
	const filters = readFilters(url.searchParams);
	const result = await api<StatsPage<GoalieStatRow>>(
		fetch,
		'/api/stats/goalies',
		apiParams('goalies', filters),
		{
			withTz: true
		}
	);
	return { filters, result };
};

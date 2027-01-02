import { api } from '#lib/api.ts';
import type { ScheduleResponse } from '#lib/types.ts';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, url }) => {
	const filters = {
		team: url.searchParams.get('team') ?? '',
		home_away: url.searchParams.get('home_away') ?? '',
		status: url.searchParams.get('status') ?? 'upcoming'
	};
	const schedule = await api<ScheduleResponse>(fetch, '/api/schedule', filters, { withTz: true });
	return { filters, schedule };
};

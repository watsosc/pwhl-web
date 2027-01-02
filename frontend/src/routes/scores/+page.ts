import { api } from '#lib/api.ts';
import { todayIso } from '#lib/format.ts';
import type { CalendarDay, ScoresResponse } from '#lib/types.ts';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, url, depends }) => {
	depends('app:scores');
	const date = url.searchParams.get('date') ?? todayIso();
	const [scores, calendar] = await Promise.all([
		api<ScoresResponse>(fetch, '/api/scores', { date }, { withTz: true }),
		api<{ days: CalendarDay[] }>(fetch, '/api/scores/calendar', {}, { withTz: true }).catch(() => ({
			days: [] as CalendarDay[]
		}))
	]);
	return { date, scores, calendar: calendar.days };
};

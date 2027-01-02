import { api } from '#lib/api.ts';
import type { NewsResponse } from '#lib/types.ts';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ fetch, url }) => {
	const team = url.searchParams.get('team') ?? '';
	const news = await api<NewsResponse>(fetch, '/api/news', { team, limit: 24 });
	return { team, news };
};

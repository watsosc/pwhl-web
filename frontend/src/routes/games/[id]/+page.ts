import { error } from '@sveltejs/kit';
import { api, ApiError } from '#lib/api.ts';
import type { BoxScore, Game, LiveView, PlayEvent } from '#lib/types.ts';
import type { PageLoad } from './$types';

export type GameTab = 'gameday' | 'box' | 'preview';

const optional = <T>(p: Promise<T>): Promise<T | null> => p.catch(() => null);

export const load: PageLoad = async ({ fetch, params, url, depends }) => {
	depends('app:game');
	const id = Number(params.id);
	let game: Game;
	try {
		game = await api<Game>(fetch, `/api/games/${id}`);
	} catch (e) {
		if (e instanceof ApiError && e.status === 404) error(404, 'Game not found');
		throw e;
	}
	const started = game.status === 'live' || game.status === 'final';
	const requested = url.searchParams.get('tab') as GameTab | null;
	const defaultTab: GameTab =
		game.status === 'live' ? 'gameday' : game.status === 'final' ? 'box' : 'preview';
	const tab: GameTab = requested && (started || requested === 'preview') ? requested : defaultTab;

	const [boxResp, live, plays, preview] = await Promise.all([
		started ? optional(api<{ boxscore: BoxScore }>(fetch, `/api/games/${id}/boxscore`)) : null,
		tab === 'gameday' ? optional(api<LiveView>(fetch, `/api/games/${id}/live`)) : null,
		tab === 'gameday'
			? optional(api<{ events: PlayEvent[] }>(fetch, `/api/games/${id}/plays`))
			: null,
		tab === 'preview'
			? optional(api<{ preview: Record<string, unknown> }>(fetch, `/api/games/${id}/preview`))
			: null
	]);
	return {
		game,
		tab,
		started,
		box: boxResp?.boxscore ?? null,
		live,
		events: plays?.events ?? [],
		preview: preview?.preview ?? null
	};
};

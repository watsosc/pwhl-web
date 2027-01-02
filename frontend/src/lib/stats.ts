// Shared stats-page logic: URL <-> filter state, columns, split presets.
import type { GoalieStatRow, SkaterStatRow } from './types.ts';
import { fixed, pct1, pct3, signed } from './format.ts';

export type Kind = 'skaters' | 'goalies';

export interface Column<Row> {
	key: string;
	label: string;
	title: string;
	sort?: string; // backend sort key; omitted = not sortable
	value: (row: Row) => string | number;
	expanded?: boolean; // only in the Expanded view
}

export const SKATER_COLUMNS: Column<SkaterStatRow>[] = [
	{
		key: 'gp',
		label: 'GP',
		title: 'Games played',
		sort: 'games_played',
		value: (r) => r.games_played
	},
	{ key: 'g', label: 'G', title: 'Goals', sort: 'goals', value: (r) => r.goals },
	{ key: 'a', label: 'A', title: 'Assists', sort: 'assists', value: (r) => r.assists },
	{ key: 'p', label: 'P', title: 'Points', sort: 'points', value: (r) => r.points },
	{
		key: 'pm',
		label: '+/-',
		title: 'Plus/minus',
		sort: 'plus_minus',
		value: (r) => signed(r.plus_minus)
	},
	{
		key: 'pim',
		label: 'PIM',
		title: 'Penalty minutes',
		sort: 'penalty_minutes',
		value: (r) => r.penalty_minutes
	},
	{ key: 'sog', label: 'SOG', title: 'Shots on goal', sort: 'shots', value: (r) => r.shots },
	{
		key: 'shp',
		label: 'SH%',
		title: 'Shooting percentage',
		sort: 'shooting_pct',
		value: (r) => pct1(r.shooting_pct)
	},
	{
		key: 'ppg',
		label: 'PPG',
		title: 'Power-play goals',
		sort: 'power_play_goals',
		value: (r) => r.power_play_goals ?? '-'
	},
	{
		key: 'ppa',
		label: 'PPA',
		title: 'Power-play assists',
		sort: 'power_play_assists',
		value: (r) => r.power_play_assists ?? '-',
		expanded: true
	},
	{
		key: 'shg',
		label: 'SHG',
		title: 'Short-handed goals',
		sort: 'short_handed_goals',
		value: (r) => r.short_handed_goals ?? '-',
		expanded: true
	},
	{
		key: 'gwg',
		label: 'GWG',
		title: 'Game-winning goals',
		sort: 'game_winning_goals',
		value: (r) => r.game_winning_goals ?? '-'
	},
	{
		key: 'ppgp',
		label: 'P/GP',
		title: 'Points per game',
		sort: 'points_per_game',
		value: (r) => fixed(r.points_per_game)
	},
	{
		key: 'hit',
		label: 'HIT',
		title: 'Hits',
		sort: 'hits',
		value: (r) => r.hits ?? '-',
		expanded: true
	},
	{
		key: 'blk',
		label: 'BLK',
		title: 'Blocked shots',
		sort: 'blocked_shots',
		value: (r) => r.blocked_shots ?? '-',
		expanded: true
	},
	{
		key: 'fo',
		label: 'FO%',
		title: 'Faceoff win percentage',
		sort: 'faceoff_pct',
		value: (r) => pct1(r.faceoff_pct),
		expanded: true
	},
	{
		key: 'toi',
		label: 'TOI/GP',
		title: 'Average time on ice',
		sort: 'toi_per_game_seconds',
		value: (r) => r.toi_per_game ?? '-'
	}
];

export const GOALIE_COLUMNS: Column<GoalieStatRow>[] = [
	{
		key: 'gp',
		label: 'GP',
		title: 'Games played',
		sort: 'games_played',
		value: (r) => r.games_played
	},
	{ key: 'w', label: 'W', title: 'Wins', sort: 'wins', value: (r) => r.wins },
	{ key: 'l', label: 'L', title: 'Regulation losses', sort: 'losses', value: (r) => r.losses },
	{ key: 'otl', label: 'OTL', title: 'Overtime losses', value: (r) => r.ot_losses },
	{ key: 'sol', label: 'SOL', title: 'Shootout losses', value: (r) => r.shootout_losses },
	{
		key: 'sa',
		label: 'SA',
		title: 'Shots against',
		sort: 'shots_against',
		value: (r) => r.shots_against
	},
	{ key: 'sv', label: 'SV', title: 'Saves', sort: 'saves', value: (r) => r.saves },
	{
		key: 'ga',
		label: 'GA',
		title: 'Goals against',
		sort: 'goals_against',
		value: (r) => r.goals_against
	},
	{
		key: 'svp',
		label: 'SV%',
		title: 'Save percentage',
		sort: 'save_pct',
		value: (r) => pct3(r.save_pct)
	},
	{
		key: 'gaa',
		label: 'GAA',
		title: 'Goals-against average',
		sort: 'gaa',
		value: (r) => fixed(r.gaa)
	},
	{ key: 'so', label: 'SO', title: 'Shutouts', sort: 'shutouts', value: (r) => r.shutouts },
	{
		key: 'min',
		label: 'MIN',
		title: 'Minutes played',
		sort: 'minutes',
		value: (r) => r.minutes ?? '-',
		expanded: true
	}
];

export const DEFAULT_SORT: Record<Kind, string> = { skaters: 'points', goalies: 'save_pct' };
export const PAGE_SIZE = 50;

// Mirrors the backend: stats where lower is better sort ascending by default.
const ASCENDING_BY_DEFAULT = new Set(['gaa', 'goals_against', 'losses', 'name']);

export function defaultOrder(sort: string): 'asc' | 'desc' {
	return ASCENDING_BY_DEFAULT.has(sort) ? 'asc' : 'desc';
}

/** Filters as they appear in the URL. Empty string = not set. */
export interface StatFilters {
	season: string;
	team: string;
	position: string;
	rookies: string;
	active: string;
	min_games: string;
	sort: string;
	order: string;
	split: string; // '' | home | away | last5 | last10 | opponent | dates
	opponent: string;
	date_from: string;
	date_to: string;
	page: string;
	view: string; // '' | expanded
}

const KEYS: (keyof StatFilters)[] = [
	'season',
	'team',
	'position',
	'rookies',
	'active',
	'min_games',
	'sort',
	'order',
	'split',
	'opponent',
	'date_from',
	'date_to',
	'page',
	'view'
];

export function readFilters(params: URLSearchParams): StatFilters {
	return Object.fromEntries(KEYS.map((k) => [k, params.get(k) ?? ''])) as unknown as StatFilters;
}

export function filtersToSearch(filters: StatFilters): string {
	const params = new URLSearchParams();
	for (const k of KEYS) if (filters[k]) params.set(k, filters[k]);
	const qs = params.toString();
	return qs ? `?${qs}` : '';
}

/** Translate URL filters into /api/stats/* query parameters. */
export function apiParams(kind: Kind, f: StatFilters): Record<string, string | number> {
	const page = Math.max(1, Number(f.page) || 1);
	const out: Record<string, string | number> = {
		season: f.season,
		team: f.team,
		rookies: f.rookies === '1' ? 'true' : '',
		active: f.active === '1' ? 'true' : '',
		min_games: f.min_games,
		sort: f.sort || DEFAULT_SORT[kind],
		order: f.order,
		limit: PAGE_SIZE,
		offset: (page - 1) * PAGE_SIZE
	};
	if (kind === 'skaters') out.position = f.position;
	switch (f.split) {
		case 'home':
		case 'away':
			out.home_away = f.split;
			break;
		case 'last5':
			out.last_n = 5;
			break;
		case 'last10':
			out.last_n = 10;
			break;
		case 'opponent':
			out.opponent = f.opponent;
			break;
		case 'dates':
			out.date_from = f.date_from;
			out.date_to = f.date_to;
			break;
	}
	return out;
}

export const SPLITS = [
	{ value: '', label: 'Full season' },
	{ value: 'home', label: 'Home games' },
	{ value: 'away', label: 'Away games' },
	{ value: 'last5', label: 'Last 5 games' },
	{ value: 'last10', label: 'Last 10 games' },
	{ value: 'opponent', label: 'Vs. opponent' },
	{ value: 'dates', label: 'Date range' }
];

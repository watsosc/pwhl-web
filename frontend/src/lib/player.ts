// Column definitions for player pages. Rows come from two sources with different key
// names (our season tables vs. the feed's career/game-log rows), so getters try both.
import { fixed, pct1, pct3, signed } from './format.ts';
import type { StatRow } from './types.ts';

export interface PCol {
	label: string;
	title: string;
	value: (r: StatRow) => string | number;
}

const n = (r: StatRow, ...keys: string[]): number | null => {
	for (const k of keys) {
		const v = r[k];
		if (v !== null && v !== undefined && v !== '') return Number(v);
	}
	return null;
};
const s = (r: StatRow, ...keys: string[]): string => {
	const v = n(r, ...keys);
	return v === null ? '-' : String(v);
};

export const SKATER_SEASON: PCol[] = [
	{ label: 'GP', title: 'Games played', value: (r) => s(r, 'games_played') },
	{ label: 'G', title: 'Goals', value: (r) => s(r, 'goals') },
	{ label: 'A', title: 'Assists', value: (r) => s(r, 'assists') },
	{ label: 'P', title: 'Points', value: (r) => s(r, 'points') },
	{ label: '+/-', title: 'Plus/minus', value: (r) => signed(n(r, 'plus_minus', 'plusminus')) },
	{ label: 'PIM', title: 'Penalty minutes', value: (r) => s(r, 'penalty_minutes') },
	{ label: 'SOG', title: 'Shots on goal', value: (r) => s(r, 'shots') },
	{ label: 'PPG', title: 'Power-play goals', value: (r) => s(r, 'power_play_goals') },
	{ label: 'SHG', title: 'Short-handed goals', value: (r) => s(r, 'short_handed_goals') },
	{ label: 'GWG', title: 'Game-winning goals', value: (r) => s(r, 'game_winning_goals') },
	{
		label: 'SH%',
		title: 'Shooting percentage',
		value: (r) => pct1(n(r, 'shooting_pct', 'shooting_percentage'))
	}
];

export const GOALIE_SEASON: PCol[] = [
	{ label: 'GP', title: 'Games played', value: (r) => s(r, 'games_played') },
	{ label: 'W', title: 'Wins', value: (r) => s(r, 'wins') },
	{ label: 'L', title: 'Losses', value: (r) => s(r, 'losses') },
	{ label: 'OTL', title: 'Overtime losses', value: (r) => s(r, 'ot_losses') },
	{ label: 'SOL', title: 'Shootout losses', value: (r) => s(r, 'shootout_losses') },
	{ label: 'SV', title: 'Saves', value: (r) => s(r, 'saves') },
	{ label: 'GA', title: 'Goals against', value: (r) => s(r, 'goals_against') },
	{ label: 'SV%', title: 'Save percentage', value: (r) => pct3(n(r, 'save_pct', 'savepct')) },
	{
		label: 'GAA',
		title: 'Goals-against average',
		value: (r) => fixed(n(r, 'gaa', 'goals_against_average'))
	},
	{ label: 'SO', title: 'Shutouts', value: (r) => s(r, 'shutouts') },
	{ label: 'MIN', title: 'Minutes', value: (r) => s(r, 'minutes', 'minutes_played') }
];

export const SKATER_GAME: PCol[] = [
	{ label: 'G', title: 'Goals', value: (r) => s(r, 'goals') },
	{ label: 'A', title: 'Assists', value: (r) => s(r, 'assists') },
	{ label: 'P', title: 'Points', value: (r) => s(r, 'points') },
	{ label: '+/-', title: 'Plus/minus', value: (r) => signed(n(r, 'plusminus', 'plus_minus')) },
	{ label: 'PIM', title: 'Penalty minutes', value: (r) => s(r, 'penalty_minutes') },
	{ label: 'SOG', title: 'Shots on goal', value: (r) => s(r, 'shots') },
	{ label: 'HIT', title: 'Hits', value: (r) => s(r, 'hits') },
	{ label: 'BLK', title: 'Blocked shots', value: (r) => s(r, 'shots_blocked_by_player') },
	{ label: 'PPG', title: 'Power-play goals', value: (r) => s(r, 'pp') },
	{
		label: 'FO%',
		title: 'Faceoff win %',
		value: (r) => (n(r, 'faceoffsTaken') ? pct1(n(r, 'faceoffPercentage')) : '-')
	},
	{ label: 'TOI', title: 'Time on ice', value: (r) => String(r.ice_time_minutes_seconds ?? '-') }
];

export const GOALIE_GAME: PCol[] = [
	{
		label: 'DEC',
		title: 'Decision',
		value: (r) =>
			n(r, 'win')
				? 'W'
				: n(r, 'loss')
					? 'L'
					: n(r, 'ot_loss')
						? 'OTL'
						: n(r, 'shootout_loss')
							? 'SOL'
							: '-'
	},
	{ label: 'SA', title: 'Shots against', value: (r) => s(r, 'shots_against') },
	{ label: 'GA', title: 'Goals against', value: (r) => s(r, 'goals_against') },
	{ label: 'SV', title: 'Saves', value: (r) => s(r, 'saves') },
	{ label: 'SV%', title: 'Save percentage', value: (r) => pct3(n(r, 'svpct')) },
	{ label: 'TOI', title: 'Time on ice', value: (r) => String(r.minutes ?? '-') }
];

/** Plain-text paragraphs from the feed's bio HTML (rendered as text, never as HTML). */
export function bioParagraphs(html: string | null): string[] {
	if (!html || typeof DOMParser === 'undefined') return [];
	const doc = new DOMParser().parseFromString(html, 'text/html');
	return [...doc.querySelectorAll('p')]
		.map((p) => p.textContent?.replace(/\s+/g, ' ').trim() ?? '')
		.filter((t) => t.length > 0);
}

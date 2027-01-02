// Human-readable descriptions for play-by-play events.
import { shortName } from './format.ts';
import type { PlayEvent, PlayerRef } from './types.ts';

const name = (p: PlayerRef | undefined) => (p ? shortName(p) : 'Unknown');
const text = (v: unknown, fallback = ''): string =>
	typeof v === 'string' || typeof v === 'number' ? String(v) : fallback;

export const EVENT_LABELS: Record<string, string> = {
	goal: 'Goal',
	shot: 'Shot',
	blocked_shot: 'Blocked shot',
	hit: 'Hit',
	faceoff: 'Faceoff',
	penalty: 'Penalty',
	goalie_change: 'Goalie change',
	shootout: 'Shootout'
};

export function describe(e: PlayEvent): string {
	const d = e.details;
	const main = e.players.player_id;
	const second = e.players.secondary_player_id;
	const goalie = e.players.goalie_id;
	switch (e.type) {
		case 'goal': {
			const flags = [
				d.power_play && 'PPG',
				d.short_handed && 'SHG',
				d.empty_net && 'EN',
				d.penalty_shot && 'PS'
			].filter(Boolean);
			const assists = e.players.assists ?? (second ? [second] : []);
			const assist = assists.length
				? ` (${assists.map((a) => name(a)).join(', ')})`
				: ' (unassisted)';
			return `${name(main)}${assist}${flags.length ? ` · ${flags.join(' ')}` : ''}`;
		}
		case 'shot': {
			const type = d.shot_type ? ` (${text(d.shot_type).toLowerCase()})` : '';
			return `${name(main)} shot${type}${goalie ? `, saved by ${name(goalie)}` : ''}`;
		}
		case 'blocked_shot':
			return `${name(main)} shot blocked by ${name(second)}`;
		case 'hit':
			return `${name(main)} hit ${name(second)}`;
		case 'faceoff':
			return `${name(main)} won faceoff vs ${name(second)}`;
		case 'penalty':
			return `${main ? name(main) : 'Bench'}: ${text(d.description, 'Penalty')} (${text(d.minutes, '2')} min)`;
		case 'goalie_change':
			if (!main && second) return `${name(second)} pulled for an extra attacker`;
			return `${name(main)} in net${second ? ` for ${name(second)}` : ''}`;
		case 'shootout':
			return `${name(main)} ${d.is_goal ? 'scored' : 'missed'}${goalie ? ` vs ${name(goalie)}` : ''}`;
		default:
			return EVENT_LABELS[e.type] ?? e.type;
	}
}

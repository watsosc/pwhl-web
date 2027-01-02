// Formatting helpers shared across pages. Pure functions (unit tested in format.spec.ts).

import type { Game, PlayerRef } from './types';

/** Seconds -> "m:ss" (clock / time on ice). */
export function clock(seconds: number | null | undefined): string {
	if (seconds === null || seconds === undefined || Number.isNaN(seconds)) return '';
	const s = Math.max(0, Math.round(seconds));
	return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

/** Period number -> "1st" / "2nd" / "3rd" / "OT" / "2OT". */
export function periodLabel(period: number | null | undefined): string {
	if (!period) return '';
	if (period <= 3) return ['1st', '2nd', '3rd'][period - 1];
	const ot = period - 3;
	return ot === 1 ? 'OT' : `${ot}OT`;
}

/** Percentage stored as a fraction (.653) -> ".653". */
export function pct3(value: number | null | undefined): string {
	if (value === null || value === undefined) return '-';
	const text = value.toFixed(3);
	return text.startsWith('0') ? text.slice(1) : text;
}

/** Percentage stored 0-100 (58.2) -> "58.2". */
export function pct1(value: number | null | undefined): string {
	if (value === null || value === undefined) return '-';
	return value.toFixed(1);
}

export function fixed(value: number | null | undefined, digits = 2): string {
	if (value === null || value === undefined) return '-';
	return value.toFixed(digits);
}

export function signed(value: number | null | undefined): string {
	if (value === null || value === undefined) return '-';
	return value > 0 ? `+${value}` : String(value);
}

export function num(value: number | string | null | undefined): string {
	if (value === null || value === undefined || value === '') return '-';
	return String(value);
}

export function playerName(p: Pick<PlayerRef, 'first_name' | 'last_name'> | null | undefined) {
	if (!p) return '';
	return [p.first_name, p.last_name].filter(Boolean).join(' ');
}

export function shortName(p: Pick<PlayerRef, 'first_name' | 'last_name'> | null | undefined) {
	if (!p) return '';
	return p.first_name ? `${p.first_name[0]}. ${p.last_name ?? ''}` : (p.last_name ?? '');
}

// -- dates ---------------------------------------------------------------------------

/** Local calendar date (YYYY-MM-DD) for a Date in the viewer's time zone. */
export function isoDate(d: Date): string {
	const y = d.getFullYear();
	const m = String(d.getMonth() + 1).padStart(2, '0');
	const day = String(d.getDate()).padStart(2, '0');
	return `${y}-${m}-${day}`;
}

/** Parse "YYYY-MM-DD" as a local date (no UTC shift). */
export function parseIsoDate(value: string): Date {
	const [y, m, d] = value.split('-').map(Number);
	return new Date(y, m - 1, d);
}

export function addDays(value: string, days: number): string {
	const d = parseIsoDate(value);
	d.setDate(d.getDate() + days);
	return isoDate(d);
}

export function todayIso(): string {
	return isoDate(new Date());
}

export function formatDay(value: string, style: 'long' | 'short' = 'long'): string {
	const d = parseIsoDate(value);
	return d.toLocaleDateString(undefined, {
		weekday: style,
		month: style === 'long' ? 'long' : 'short',
		day: 'numeric'
	});
}

export function weekdayShort(value: string): string {
	return parseIsoDate(value).toLocaleDateString(undefined, { weekday: 'short' }).toUpperCase();
}

export function monthDay(value: string): string {
	return parseIsoDate(value)
		.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
		.toUpperCase();
}

/** Short zone name ("EST", "PST"). Many locales only offer "GMT-5", so ask en-US. */
export function zoneAbbr(date: Date): string {
	const part = new Intl.DateTimeFormat('en-US', { timeZoneName: 'short' })
		.formatToParts(date)
		.find((p) => p.type === 'timeZoneName');
	return part?.value ?? '';
}

/** Start time in the viewer's zone and locale, e.g. "7:00 PM EST". */
export function startTime(iso: string | null, tbd = false): string {
	if (!iso || tbd) return 'TBD';
	const date = new Date(iso);
	const time = date.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' });
	return `${time} ${zoneAbbr(date)}`.trim();
}

export function age(birthDate: string | null): number | null {
	if (!birthDate) return null;
	const born = parseIsoDate(birthDate);
	const now = new Date();
	let years = now.getFullYear() - born.getFullYear();
	const beforeBirthday =
		now.getMonth() < born.getMonth() ||
		(now.getMonth() === born.getMonth() && now.getDate() < born.getDate());
	if (beforeBirthday) years -= 1;
	return years;
}

// -- game status -----------------------------------------------------------------------

/** Short status line for a game: "7:00 PM EST", "12:34 2nd", "End 1st", "Final/OT". */
export function gameStatusLine(game: Game): string {
	if (game.status === 'final') {
		const base = game.official === false ? 'Unofficial Final' : 'Final';
		return game.final_type && game.final_type !== 'REG' ? `${base}/${game.final_type}` : base;
	}
	if (game.status === 'live') {
		const label = game.period_label ?? periodLabel(game.period);
		if (game.intermission) return `End ${periodLabel(game.period)}`;
		return `${clock(game.clock_seconds)} ${label}`.trim();
	}
	return startTime(game.start_time, game.time_tbd);
}

export function isLive(game: Pick<Game, 'status'>): boolean {
	return game.status === 'live';
}

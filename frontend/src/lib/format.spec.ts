import { describe, expect, it } from 'vitest';
import {
	addDays,
	clock,
	gameStatusLine,
	isoDate,
	parseIsoDate,
	pct1,
	pct3,
	periodLabel,
	shortName,
	signed
} from './format';
import type { Game } from './types';

describe('clock', () => {
	it('formats seconds as m:ss', () => {
		expect(clock(0)).toBe('0:00');
		expect(clock(65)).toBe('1:05');
		expect(clock(1200)).toBe('20:00');
		expect(clock(null)).toBe('');
	});
});

describe('periodLabel', () => {
	it('handles regulation and overtime', () => {
		expect([1, 2, 3, 4, 5].map(periodLabel)).toEqual(['1st', '2nd', '3rd', 'OT', '2OT']);
		expect(periodLabel(null)).toBe('');
	});
});

describe('number formats', () => {
	it('drops the leading zero on 3-decimal rates', () => {
		expect(pct3(0.653)).toBe('.653');
		expect(pct3(1)).toBe('1.000');
		expect(pct3(null)).toBe('-');
	});
	it('formats percentages and signed values', () => {
		expect(pct1(58.23)).toBe('58.2');
		expect(signed(3)).toBe('+3');
		expect(signed(-2)).toBe('-2');
		expect(signed(0)).toBe('0');
	});
	it('abbreviates first names', () => {
		expect(shortName({ first_name: 'Marie-Philip', last_name: 'Poulin' })).toBe('M. Poulin');
	});
});

describe('dates', () => {
	it('round-trips local ISO dates without UTC drift', () => {
		expect(isoDate(parseIsoDate('2026-12-31'))).toBe('2026-12-31');
		expect(addDays('2026-12-31', 1)).toBe('2027-01-01');
		expect(addDays('2027-03-01', -1)).toBe('2027-02-28');
	});
});

describe('gameStatusLine', () => {
	const base = {
		status: 'live',
		period: 2,
		period_label: '2nd',
		clock_seconds: 872,
		intermission: false,
		final_type: null,
		official: null,
		start_time: '2027-01-02T17:00:00+00:00',
		time_tbd: false
	} as unknown as Game;

	it('shows the clock while live', () => {
		expect(gameStatusLine(base)).toBe('14:32 2nd');
	});
	it('shows intermissions', () => {
		expect(gameStatusLine({ ...base, intermission: true, clock_seconds: 0 })).toBe('End 2nd');
	});
	it('labels unofficial and non-regulation finals', () => {
		expect(gameStatusLine({ ...base, status: 'final', official: false, final_type: 'REG' })).toBe(
			'Unofficial Final'
		);
		expect(gameStatusLine({ ...base, status: 'final', official: true, final_type: 'SO' })).toBe(
			'Final/SO'
		);
	});
	it('shows TBD for unscheduled times', () => {
		expect(gameStatusLine({ ...base, status: 'scheduled', time_tbd: true })).toBe('TBD');
	});
});

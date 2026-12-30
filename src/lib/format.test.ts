import { expect, it } from 'vitest';
import { formatDuration, formatMb, formatSince, formatTime, parseUtc } from './format.ts';

it('formatTime shows the date of events that are older than a day', () => {
	const now = new Date(2026, 0, 2, 13, 4, 5).getTime();
	expect(formatTime(new Date(now), now)).toBe('13:04:05');
	expect(formatTime(new Date(now - 86_400_000), now)).toMatch(/1/);
	expect(formatTime(new Date(now - 86_400_000), now)).not.toContain(':');
});

it('formatDuration', () => {
	expect(formatDuration(3.14)).toBe('3.1 s');
	expect(formatDuration(42.4)).toBe('42 s');
	expect(formatDuration(600)).toBe('10 min');
	expect(formatDuration(3599)).toBe('1 h 0 min');
	expect(formatDuration(7800)).toBe('2 h 10 min');
	expect(formatDuration(76 * 3600)).toBe('3 days 4 h');
});

it('formatSince has the date if it was not today', () => {
	const now = new Date(2026, 0, 2, 13, 4);
	expect(formatSince(+new Date(2026, 0, 2, 0, 5), now)).toBe('00:05');
	expect(formatSince(+new Date(2026, 0, 1, 23, 5), now)).toMatch(/1.*23:05/);
});

it('formatMb', () => {
	expect(formatMb(0.25)).toBe('0.3 MB');
	expect(formatMb(1536)).toBe('1.5 GB');
});

it('parseUtc reads times without a time zone as UTC', () => {
	expect(parseUtc('2026-01-02 03:04:05').toISOString()).toBe('2026-01-02T03:04:05.000Z');
	expect(parseUtc('2026-01-02T03:04:05Z').toISOString()).toBe('2026-01-02T03:04:05.000Z');
});

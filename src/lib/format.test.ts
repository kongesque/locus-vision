import { expect, it } from 'vitest';
import { formatClock, formatDuration, formatMb, formatTime, parseUtc } from './format.ts';

it('formatTime shows the date of events that are older than a day', () => {
	const now = new Date(2026, 0, 2, 13, 4, 5).getTime();
	expect(formatTime(new Date(now), now)).toBe('13:04:05');
	expect(formatTime(new Date(now - 86_400_000), now)).toMatch(/1/);
	expect(formatTime(new Date(now - 86_400_000), now)).not.toContain(':');
});

it('formatClock', () => {
	expect(formatClock(65)).toBe('1:05');
	expect(formatClock(3725)).toBe('1:02:05');
});

it('formatDuration', () => {
	expect(formatDuration(3.14)).toBe('3.1 s');
	expect(formatDuration(42.4)).toBe('42 s');
	expect(formatDuration(600)).toBe('10 min');
	expect(formatDuration(3599)).toBe('1 h 0 min');
	expect(formatDuration(7800)).toBe('2 h 10 min');
});

it('formatMb', () => {
	expect(formatMb(0.25)).toBe('0.3 MB');
	expect(formatMb(1536)).toBe('1.5 GB');
});

it('parseUtc reads times without a time zone as UTC', () => {
	expect(parseUtc('2026-01-02 03:04:05').toISOString()).toBe('2026-01-02T03:04:05.000Z');
	expect(parseUtc('2026-01-02T03:04:05Z').toISOString()).toBe('2026-01-02T03:04:05.000Z');
});

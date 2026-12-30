import { expect, it } from 'vitest';
import { formatClock, formatDuration, formatMb, parseUtc, relativeTime } from './format.ts';

it('relativeTime', () => {
	const now = 1_000_000_000_000;
	const ago = (seconds: number) => relativeTime(now / 1000 - seconds, now);
	expect(ago(-5)).toBe('just now');
	expect(ago(59)).toBe('just now');
	expect(ago(60)).toBe('1 min ago');
	expect(ago(3600 * 2)).toBe('2 h ago');
	expect(ago(86400 * 3)).toBe('3 d ago');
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

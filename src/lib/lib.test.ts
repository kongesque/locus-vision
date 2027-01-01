import { expect, it } from 'vitest';
import { averageDwell, usualText, type Usual } from './analytics.ts';
import { errorDetail } from './api.ts';
import { addRound, checkResult, errorRange } from './check.ts';
import { canEdit } from './permissions.ts';
import type { Zone } from './types.ts';
import { countsOf, nextColor } from './zones.ts';

it('canEdit only allows admins', () => {
	expect(canEdit({ role: 'admin' })).toBe(true);
	expect(canEdit({ role: 'viewer' })).toBe(false);
});

it('errorDetail finds the message of the API', async () => {
	const detail = (body: string, status = 400) => errorDetail(new Response(body, { status }));
	expect(await detail('{"detail":"Camera not found"}')).toBe('Camera not found');
	expect(await detail('{"detail":[{"msg":"Value error, Name cannot be empty"}]}')).toBe(
		'Name cannot be empty'
	);
	expect(await detail('<html>', 502)).toBe('The server is not reachable');
	expect(await detail('<html>', 500)).toBe('The server answered with error 500.');
});

it('averageDwell weighs hours by their visits', () => {
	const row = { bucket: '', zone_id: '', zone: '', direction: null };
	const rows = [
		{ ...row, visits: 9, avg_dwell_time: 10 },
		{ ...row, visits: 1, avg_dwell_time: 110 },
		{ ...row, visits: 50, avg_dwell_time: null }
	];
	expect(averageDwell(rows)).toBe(20);
	expect(averageDwell([])).toBe(0);
});

it('nextColor takes the first color that is free', () => {
	const zone = { id: 'a', name: 'A', type: 'polygon', points: [], classes: [], direction: 'both' };
	const first = { ...zone, color: nextColor([]) } as Zone;
	expect(nextColor([first])).not.toBe(first.color);
});

it('countsOf keeps in and out of a line apart', () => {
	const zone = { id: 'a', name: 'Hall', type: 'polygon' } as Zone;
	const ids = (zones: Zone[]) => countsOf(zones).map((count) => count.id);
	expect(ids([zone, { ...zone, id: 'b', type: 'line' }])).toEqual(['a', 'b:in', 'b:out']);
	expect(ids([])).toEqual(['view']);
});

it('usualText', () => {
	const usual: Usual = {
		complete: true,
		weeks: 4,
		min_weeks: 3,
		until_hour: 12,
		usual: 45,
		unusual: null,
		hours: []
	};
	expect(usualText(usual, 'Friday', true)).toBe('A Friday usually has about 45 by now.');
	expect(usualText({ ...usual, unusual: 'fewer' }, 'Friday', false)).toBe(
		'Fewer than usual for a Friday, which has about 45.'
	);
	expect(usualText({ ...usual, weeks: 1, usual: null }, 'Friday', true)).toBe(
		'Can be compared after 3 Fridays. So far: 1.'
	);
	expect(usualText({ ...usual, complete: false }, 'Friday', true)).toContain('Not compared');
});

it('errorRange', () => {
	const range = (wrong: number, count: number) =>
		errorRange(wrong, count).map((share) => Math.round(share * 1000) / 10);
	expect(range(2, 24)).toEqual([1, 27]);
	expect(range(0, 20)).toEqual([0, 16.8]);
	expect(range(1, 50)).toEqual([0.1, 10.6]);
	expect(range(5, 5)).toEqual([47.8, 100]);
});

it('checkResult', () => {
	const result = (...counts: [number, number][]) =>
		checkResult(counts.map(([by_hand, by_locus], i) => ({ count: `${i}`, by_hand, by_locus })));
	expect(result([14, 13], [10, 9])).toEqual({
		byHand: 24,
		byLocus: 22,
		text: '8% too few',
		range: '1% to 27%'
	});
	expect(result([24, 26]).text).toBe('8% too many');
	// The sum is right, but not in and out.
	expect(result([10, 12], [10, 8]).text).toBe('20% wrong');
	expect(result([20, 20], [0, 0])).toMatchObject({ text: 'No difference', range: 'up to 17%' });
	expect(result([300, 299]).text).toBe('Less than 1% too few');
	expect(result([5, 12]).range).toBe('');
});

it('addRound', () => {
	const round = [{ count: 'a', by_hand: 3, by_locus: 2 }];
	expect(addRound([], round)).toEqual(round);
	expect(addRound(round, round)).toEqual([{ count: 'a', by_hand: 6, by_locus: 4 }]);
});

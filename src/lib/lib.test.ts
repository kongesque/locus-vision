import { expect, it } from 'vitest';
import { averageDwell, usualText, type Usual } from './analytics.ts';
import { errorDetail } from './api.ts';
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

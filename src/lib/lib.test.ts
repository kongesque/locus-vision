import { expect, it } from 'vitest';
import { averageDwell } from './analytics.ts';
import { errorDetail } from './api.ts';
import { canEdit } from './permissions.ts';
import { labelsIn, objectsOverTime } from './timeline.ts';
import type { Zone } from './types.ts';
import { nextColor } from './zones.ts';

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

it('objectsOverTime takes the most objects in each part', () => {
	const frame = (timestamp: number, ...labels: string[]) => ({
		timestamp,
		boxes: labels.map((label) => ({ label }))
	});
	const data = {
		frames: [frame(0, 'car'), frame(1, 'car', 'person'), frame(9, 'person'), frame(10)]
	};
	expect(labelsIn(data)).toEqual(['car', 'person']);
	expect(objectsOverTime(data, 2)).toEqual([2, 1]);
	expect(objectsOverTime(data, 2, 'car')).toEqual([1, 0]);
	expect(objectsOverTime(data, 5)).toEqual([2, 2, 2, 2, 1]);
	expect(objectsOverTime({ frames: [] }, 2)).toEqual([0, 0]);
});

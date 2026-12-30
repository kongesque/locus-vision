import { expect, it } from 'vitest';
import { averageDwell } from './analytics';
import { errorDetail } from './error-detail';
import { newId } from './id';
import { canEdit } from './permissions';
import { labelsIn, objectsOverTime } from './timeline';
import { nextColor, parseZones } from './zones';

it('newId makes different IDs that are safe in file names', () => {
	expect(newId()).toMatch(/^[0-9a-f]{32}$/);
	expect(newId()).not.toBe(newId());
});

it('canEdit only allows admins', () => {
	expect(canEdit({ role: 'admin' })).toBe(true);
	expect(canEdit({ role: 'viewer' })).toBe(false);
	expect(canEdit(null)).toBe(false);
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
	const row = { bucket: '', zone_id: '', zone: '' };
	const rows = [
		{ ...row, visits: 9, avg_dwell_time: 10 },
		{ ...row, visits: 1, avg_dwell_time: 110 }
	];
	expect(averageDwell(rows)).toBe(20);
	expect(averageDwell([])).toBe(0);
});

it('parseZones completes zones and survives bad data', () => {
	expect(parseZones('oops')).toEqual([]);
	expect(parseZones(null)).toEqual([]);
	const [zone] = parseZones('[{"id":"a","points":[]}]');
	expect(zone).toMatchObject({ id: 'a', name: 'Zone 1', type: 'polygon', classes: [] });
	expect(nextColor([zone])).not.toBe(zone.color);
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
	expect(objectsOverTime({ frames: [] }, 2)).toEqual([0, 0]);
});

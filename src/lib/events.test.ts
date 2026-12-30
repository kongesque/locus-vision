import { describe, expect, it } from 'vitest';
import {
	eventsToCsv,
	eventsToJson,
	isAlert,
	MAX_EVENTS,
	mergeEvents,
	typeLabel,
	type CameraEvent
} from './events.ts';

function event(timestamp: number, message = 'Person entered Door', type = 'zone'): CameraEvent {
	return { type, message, zone: 'Door', timestamp };
}

describe('mergeEvents', () => {
	it('keeps the newest first and skips events it already has', () => {
		const merged = mergeEvents([event(3), event(1)], [event(3), event(2)]);
		expect(merged.map((e) => e.timestamp)).toEqual([3, 2, 1]);
	});

	it('keeps two events of the same moment', () => {
		expect(mergeEvents([event(1, 'Car')], [event(1, 'Bus')])).toHaveLength(2);
	});

	it('drops the oldest above the limit', () => {
		const many = Array.from({ length: MAX_EVENTS + 5 }, (_, i) => event(i));
		const merged = mergeEvents([], many);
		expect(merged).toHaveLength(MAX_EVENTS);
		expect(merged[0].timestamp).toBe(MAX_EVENTS + 4);
	});
});

describe('eventsToCsv', () => {
	it('writes a header and one row for each event', () => {
		expect(eventsToCsv([event(0)])).toBe(
			'time,type,message,zone\n1970-01-01T00:00:00.000Z,zone,Person entered Door,Door'
		);
	});

	it('quotes commas and quotes', () => {
		const row = eventsToCsv([{ ...event(0, 'Left "A", then B'), zone: null }]).split('\n')[1];
		expect(row).toBe('1970-01-01T00:00:00.000Z,zone,"Left ""A"", then B",');
	});
});

it('eventsToJson writes valid JSON', () => {
	expect(JSON.parse(eventsToJson([event(0)]))).toEqual([
		{ time: '1970-01-01T00:00:00.000Z', type: 'zone', message: 'Person entered Door', zone: 'Door' }
	]);
});

it('only wrong way events are alerts', () => {
	expect(isAlert(event(0, '', 'wrong_way'))).toBe(true);
	expect(isAlert(event(0, '', 'car'))).toBe(false);
});

it('typeLabel names known types and objects', () => {
	expect(typeLabel('line_cross')).toBe('Crossed a line');
	expect(typeLabel('traffic light')).toBe('Traffic light');
});

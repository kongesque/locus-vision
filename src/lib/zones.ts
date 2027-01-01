import type { Point, Zone } from './types.ts';

const COLORS = [
	'#fbbd05',
	'#3b82f6',
	'#10b981',
	'#ef4444',
	'#a855f7',
	'#ec4899',
	'#06b6d4',
	'#f97316'
];

/** The first color that no zone uses yet. */
export function nextColor(zones: Zone[]): string {
	const used = zones.map((zone) => zone.color);
	return COLORS.find((color) => !used.includes(color)) ?? COLORS[zones.length % COLORS.length];
}

/** Objects of a new zone. Not bicycles and motorcycles, their riders already count as people. */
export const USUAL_CLASSES = ['person', 'car', 'bus', 'truck'];

/**
 * Where to write the directions of a line, on the side where they lead to:
 * from the middle of the line, into the direction `dx`, `dy` with the length 1.
 */
export function sides([a, b]: Point[], width: number, height: number) {
	const along = { x: (b.x - a.x) * width, y: (b.y - a.y) * height };
	const length = Math.hypot(along.x, along.y) || 1;
	const middle = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
	return [
		{ name: 'Out', ...middle, dx: along.y / length, dy: -along.x / length },
		{ name: 'In', ...middle, dx: -along.y / length, dy: along.x / length }
	];
}

/** What is counted: visits of an area, or crossings of a line in one direction. */
export interface Count {
	/** The name in the API, for example "a1b2" or "a1b2:in" */
	id: string;
	zoneId: string;
	name: string;
	/** Only for lines */
	direction?: 'in' | 'out';
	color?: string;
}

export function countsOf(zones: Zone[]): Count[] {
	if (zones.length === 0) return [{ id: 'view', zoneId: 'view', name: 'Whole picture' }];
	return zones.flatMap(({ id, name, color, type }) =>
		type === 'line'
			? (['in', 'out'] as const).map((direction) => ({
					id: `${id}:${direction}`,
					zoneId: id,
					name,
					direction,
					color
				}))
			: [{ id, zoneId: id, name, color }]
	);
}

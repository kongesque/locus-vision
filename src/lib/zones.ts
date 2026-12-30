import type { Zone } from './types.ts';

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

import type { Zone } from './types';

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

/** The API stores lists as JSON text. */
export function parseList<T>(json: string | null | undefined): T[] {
	try {
		const list = JSON.parse(json || '[]');
		return Array.isArray(list) ? list : [];
	} catch {
		return [];
	}
}

/** Zones as the API returns them. Older versions did not save every field. */
export function parseZones(json: string | null | undefined): Zone[] {
	return parseList<Zone>(json).map((zone, i) => ({
		...zone,
		name: zone.name || `Zone ${i + 1}`,
		type: zone.type ?? 'polygon',
		color: zone.color || COLORS[i % COLORS.length],
		classes: zone.classes ?? [],
		direction: zone.direction ?? 'both'
	}));
}

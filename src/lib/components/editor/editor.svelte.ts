import type { Point, Zone } from '#lib/types.ts';
import { nextColor, USUAL_CLASSES } from '#lib/zones.ts';

const MAX_UNDO = 50;

const DEFAULT_SHAPES: Record<Zone['type'], Point[]> = {
	polygon: [
		{ x: 0.25, y: 0.25 },
		{ x: 0.75, y: 0.25 },
		{ x: 0.75, y: 0.75 },
		{ x: 0.25, y: 0.75 }
	],
	line: [
		{ x: 0.25, y: 0.5 },
		{ x: 0.75, y: 0.5 }
	]
};

/** A random ID. `crypto.randomUUID` does not exist on pages opened over plain HTTP. */
function newId(): string {
	const bytes = crypto.getRandomValues(new Uint8Array(16));
	return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
}

/** The zones that are being drawn, with undo. Zone arrays are replaced, never changed. */
export class ZoneEditor {
	zones = $state.raw<Zone[]>([]);
	/** Objects to count in a new zone */
	classes = $state.raw(USUAL_CLASSES);
	selectedId = $state<string | null>(null);
	tool = $state<Zone['type']>('polygon');
	draft = $state.raw<Point[]>([]);
	color = $derived(nextColor(this.zones));
	#undo = $state.raw<Zone[][]>([]);

	canUndo = $derived(this.draft.length > 0 || this.#undo.length > 0);
	canFinish = $derived(this.tool === 'polygon' && this.draft.length >= 3);

	remember = () => {
		this.#undo = [...this.#undo, this.zones].slice(-MAX_UNDO);
	};

	undo = () => {
		if (this.draft.length > 0) {
			this.draft = this.draft.slice(0, -1);
			return;
		}
		const last = this.#undo.at(-1);
		if (!last) return;
		this.#undo = this.#undo.slice(0, -1);
		this.zones = last;
	};

	setTool = (tool: Zone['type']) => {
		this.tool = tool;
		this.selectedId = null;
		this.draft = [];
	};

	finish = () => {
		this.#add(this.draft);
		this.draft = [];
	};

	/** For everyone who cannot draw with a mouse. The points can be moved with the keyboard. */
	addDefaultShape = () => {
		this.draft = [];
		this.#add(DEFAULT_SHAPES[this.tool]);
	};

	change = (id: string, change: Partial<Zone>) => {
		this.remember();
		this.zones = this.zones.map((zone) => (zone.id === id ? { ...zone, ...change } : zone));
	};

	remove = (id: string) => {
		this.remember();
		this.zones = this.zones.filter((zone) => zone.id !== id);
		if (this.selectedId === id) this.selectedId = null;
	};

	#add(points: Point[]) {
		const label = this.tool === 'line' ? 'Line' : 'Zone';
		const names = this.zones.map((zone) => zone.name);
		let number = 1;
		while (names.includes(`${label} ${number}`)) number++;

		const zone: Zone = {
			id: newId(),
			name: `${label} ${number}`,
			type: this.tool,
			points,
			color: this.color,
			classes: this.classes,
			direction: 'both'
		};
		this.remember();
		this.zones = [...this.zones, zone];
		this.selectedId = zone.id;
	}
}

import { formatDate } from './format.ts';

/** An event of a camera, as the API sends it. */
export interface CameraEvent {
	/** "zone", "zone_exit", "line_cross", "wrong_way", "over_limit", "within_limit", "offline", "online", or the name of an object that appeared. */
	type: string;
	message: string;
	zone: string | null;
	/** Unix time in seconds */
	timestamp: number;
}

export const MAX_EVENTS = 200;

const TYPE_LABELS: Record<string, string> = {
	zone: 'Entered a zone',
	zone_exit: 'Left a zone',
	line_cross: 'Crossed a line',
	wrong_way: 'Wrong way',
	over_limit: 'Over the limit',
	within_limit: 'Back within the limit',
	offline: 'Camera offline',
	online: 'Camera online'
};

export function typeLabel(type: string): string {
	return TYPE_LABELS[type] ?? type.charAt(0).toUpperCase() + type.slice(1);
}

export function isAlert(event: CameraEvent): boolean {
	return ['wrong_way', 'over_limit', 'offline'].includes(event.type);
}

export function eventKey(event: CameraEvent): string {
	return `${event.timestamp} ${event.message}`;
}

/** Adds events to a list that has the newest first. Skips events that are already in it. */
export function mergeEvents(list: CameraEvent[], added: CameraEvent[]): CameraEvent[] {
	const events = new Map([...added, ...list].map((event) => [eventKey(event), event]));
	return [...events.values()].sort((a, b) => b.timestamp - a.timestamp).slice(0, MAX_EVENTS);
}

function isoTime(event: CameraEvent): string {
	return new Date(event.timestamp * 1000).toISOString();
}

function csvCell(value: string): string {
	return /[",\n]/.test(value) ? `"${value.replaceAll('"', '""')}"` : value;
}

export function eventsToCsv(events: CameraEvent[]): string {
	const rows = events.map((e) => [isoTime(e), e.type, e.message, e.zone ?? '']);
	return [['time', 'type', 'message', 'zone'], ...rows]
		.map((row) => row.map(csvCell).join(','))
		.join('\n');
}

export function eventsToJson(events: CameraEvent[]): string {
	const rows = events.map((e) => ({
		time: isoTime(e),
		type: e.type,
		message: e.message,
		zone: e.zone
	}));
	return JSON.stringify(rows, null, 2);
}

/** Browsers only allow notifications on localhost and over HTTPS. */
export function canNotify(): boolean {
	return typeof Notification !== 'undefined' && window.isSecureContext;
}

export function notify(camera: string, event: CameraEvent): void {
	if (!canNotify() || Notification.permission !== 'granted') return;
	new Notification(camera, {
		body: `${event.message} (${formatDate(new Date(event.timestamp * 1000))})`,
		icon: '/favicon.png'
	});
}

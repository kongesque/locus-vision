import { untrack } from 'svelte';
import { api } from './api.ts';
import { eventKey, mergeEvents, type CameraEvent } from './events.ts';
import type { Box } from './types.ts';
import { pageVisible } from './visibility.ts';

const RETRY_MS = [500, 1000, 2000, 5000];
/** The server sends something at least every 4 seconds. */
const SILENCE_MS = 10_000;

type Message =
	| { type: 'ping' }
	| { type: 'status'; state: 'connecting' | 'live' | 'offline'; message: string }
	| {
			type: 'update';
			fps: number;
			total_count: number;
			zone_counts: Record<string, number>;
			zone_now: Record<string, number>;
	  }
	| { type: 'events'; events: CameraEvent[] }
	| { type: 'boxes'; boxes: Box[] };

interface Options {
	/** For small tiles, this saves half of the work on the server. */
	small?: boolean;
	/** Stop asking for pictures while this is false. */
	showPicture?: () => boolean;
	/** Connect again after an error */
	retry?: () => boolean;
	/** Events that are new since the page was opened */
	onevents?: (events: CameraEvent[]) => void;
}

/**
 * The connection to a camera while the component is shown: pictures, counts and events.
 * The server sends one picture for each request. So a slow network gives fewer pictures, not late ones.
 */
export class Live {
	state = $state<'connecting' | 'live' | 'offline'>('connecting');
	/** Why there is no picture */
	message = $state('');
	/** Address of the last picture. Call `shown` when it is on the screen. */
	picture = $state('');
	/** Objects in the picture on the screen */
	boxes = $state.raw<Box[]>([]);
	fps = $state(0);
	/** Undefined until it is known */
	total = $state<number>();
	counts = $state.raw<Record<string, number>>({});
	/** How many objects are in each zone at the moment, not for lines */
	now = $state.raw<Record<string, number>>({});
	/** Newest first */
	events = $state.raw<CameraEvent[]>([]);

	#options: Options;
	#socket?: WebSocket;
	#timer?: ReturnType<typeof setTimeout>;
	#failures = 0;
	#hasEvents = false;
	/** Objects in the picture that is loading */
	#nextBoxes: Box[] = [];
	#showPicture = false;
	#asked = false;

	/** `path` is reactive. */
	constructor(path: () => string, options: Options = {}) {
		this.#options = options;
		// Derived, so that new data with the same path does not open a new connection.
		const url = $derived(location.origin.replace('http', 'ws') + path());
		$effect(() => {
			const current = url;
			untrack(() => this.#open(current));
			return () => {
				this.#close();
				this.#show();
			};
		});
		$effect(() => {
			this.#showPicture = pageVisible() && (options.showPicture?.() ?? true);
			this.#ask();
		});
	}

	shown = () => {
		this.boxes = this.#nextBoxes;
		this.#asked = false;
		this.#ask();
	};

	#ask() {
		if (this.#asked || !this.#showPicture || this.#socket?.readyState !== WebSocket.OPEN) return;
		this.#asked = true;
		this.#socket.send(this.#options.small ? 'small' : 'large');
	}

	#open(url: string) {
		const socket = new WebSocket(url);
		socket.binaryType = 'blob';
		let opened = false;
		socket.onopen = () => {
			opened = true;
			this.#asked = false;
			this.#ask();
		};
		socket.onmessage = ({ data }) => {
			this.#watch();
			if (typeof data === 'string') return this.#receive(JSON.parse(data));
			this.#failures = 0;
			this.#show(data);
		};
		socket.onclose = () => {
			this.#close();
			if (this.state !== 'offline') {
				this.state = 'offline';
				this.#clearReadings();
				this.message = opened ? 'Connection lost.' : 'The server is not reachable.';
			}
			if (!this.retrying) return;
			// Goes to the sign-in page if the session has ended.
			if (!opened) api('/api/auth/me').catch(() => {});
			const delay = RETRY_MS[Math.min(this.#failures++, RETRY_MS.length - 1)];
			this.#timer = setTimeout(() => this.#open(url), delay);
		};
		this.#socket = socket;
		this.#watch();
	}

	#close() {
		clearTimeout(this.#timer);
		if (!this.#socket) return;
		this.#socket.onclose = this.#socket.onmessage = this.#socket.onopen = null;
		this.#socket.close();
		this.#socket = undefined;
	}

	/** A server that lost its power does not close the connection. */
	#watch() {
		clearTimeout(this.#timer);
		const socket = this.#socket;
		this.#timer = setTimeout(() => socket?.onclose?.(new CloseEvent('close')), SILENCE_MS);
	}

	#show(jpeg?: Blob) {
		if (this.picture) URL.revokeObjectURL(this.picture);
		this.picture = jpeg ? URL.createObjectURL(jpeg) : '';
	}

	get retrying() {
		return this.#options.retry?.() !== false;
	}

	#clearReadings() {
		this.total = undefined;
		this.now = {};
		this.fps = 0;
	}

	#receive(message: Message) {
		if (message.type === 'status') {
			this.state = message.state;
			this.message = message.message;
			if (message.state !== 'live') this.#clearReadings();
		} else if (message.type === 'update') {
			// A newly opened socket also gets the last update of an offline camera.
			if (this.state !== 'live') return;
			this.#failures = 0;
			this.fps = message.fps;
			this.total = message.total_count;
			this.counts = message.zone_counts;
			this.now = message.zone_now;
		} else if (message.type === 'boxes') {
			this.#nextBoxes = message.boxes;
		} else if (message.type === 'events') {
			// The first message of a connection has the events of the past.
			const known = this.events.map(eventKey);
			const added = message.events.filter((event) => !known.includes(eventKey(event)));
			this.events = mergeEvents(this.events, added);
			if (this.#hasEvents) this.#options.onevents?.(added);
			this.#hasEvents = true;
		}
	}
}

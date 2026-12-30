import { api } from './api.ts';

const RETRY_MS = 5000;

/**
 * Listens to the live events of a camera until the returned function is called.
 * The browser reconnects by itself, except after an error answer from the server.
 */
export function listenToCamera(
	cameraId: string,
	onmessage: (data: unknown) => void,
	onopen: () => void
): () => void {
	let source: EventSource;
	let timer: ReturnType<typeof setTimeout> | undefined;

	function open() {
		source = new EventSource(`/api/livestream/${cameraId}/events`);
		source.onopen = onopen;
		source.onmessage = (event) => onmessage(JSON.parse(event.data));
		source.onerror = () => {
			if (source.readyState !== EventSource.CLOSED) return;
			timer = setTimeout(open, RETRY_MS);
			// Goes to the sign-in page if the session has ended.
			api('/api/auth/me').catch(() => {});
		};
	}

	open();
	return () => {
		clearTimeout(timer);
		source.close();
	};
}

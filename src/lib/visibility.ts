import { createSubscriber } from 'svelte/reactivity';

const subscribe = createSubscriber((update) => {
	document.addEventListener('visibilitychange', update);
	return () => document.removeEventListener('visibilitychange', update);
});

/** Reactive: false while the browser tab is in the background. */
export function pageVisible(): boolean {
	subscribe();
	return !document.hidden;
}

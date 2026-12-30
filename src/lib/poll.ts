import { untrack } from 'svelte';

/**
 * Runs `task` now, and again some time after it has finished. Never twice at the same time.
 * Pauses while the page is hidden. A `task` that returns false is not repeated.
 * Returns a function that stops it. An effect that calls this does not depend on what `task` reads.
 */
export function poll(task: () => Promise<boolean | void>, interval: number): () => void {
	let timer: ReturnType<typeof setTimeout> | undefined;
	let running = false;
	let stopped = false;

	async function run() {
		clearTimeout(timer);
		if (running || stopped || document.hidden) return;
		running = true;
		const again = await untrack(task).catch(() => true);
		running = false;
		if (again === false) stop();
		else if (!stopped && !document.hidden) timer = setTimeout(run, interval);
	}

	function stop() {
		stopped = true;
		clearTimeout(timer);
		document.removeEventListener('visibilitychange', run);
	}

	document.addEventListener('visibilitychange', run);
	run();
	return stop;
}

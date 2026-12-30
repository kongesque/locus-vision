import { untrack } from 'svelte';
import { errorMessage } from './api.ts';

/** State of something the user started, such as saving a form. */
export class Action {
	busy = $state(false);
	error = $state('');
	done = $state(false);

	/** Returns true when the task worked. */
	run = async (task: () => Promise<unknown>): Promise<boolean> => {
		// An effect that calls this must not run again when it ends.
		if (untrack(() => this.busy)) return false;
		this.busy = true;
		this.error = '';
		this.done = false;
		try {
			await task();
			this.done = true;
		} catch (error) {
			this.error = errorMessage(error);
		}
		this.busy = false;
		return this.done;
	};

	reset = () => {
		this.error = '';
		this.done = false;
	};
}

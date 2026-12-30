import { errorMessage } from './api.ts';
import { poll } from './poll.ts';

/** Data from the API that is loaded again every few seconds while the component is shown. */
export class Polled<T> {
	data = $state.raw<T>();
	error = $state('');
	#load: () => Promise<T>;
	#isFinal: (data: T) => boolean;

	/** Data that `isFinal` accepts will not change any more, so it is not loaded again. */
	constructor(
		load: () => Promise<T>,
		interval: number,
		isFinal: (data: T) => boolean = () => false
	) {
		this.#load = load;
		this.#isFinal = isFinal;
		$effect(() => poll(this.refresh, interval));
	}

	refresh = async (): Promise<boolean> => {
		try {
			this.data = await this.#load();
			this.error = '';
			return !this.#isFinal(this.data);
		} catch (error) {
			this.error = errorMessage(error);
			return true;
		}
	};
}

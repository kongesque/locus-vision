import { untrack } from 'svelte';
import { api, errorMessage } from './api.ts';
import { poll } from './poll.ts';
import { settings } from './settings.svelte.ts';
import type { Model, ModelList } from './types.ts';

interface Download {
	status: 'downloading' | 'done' | 'error';
	/** 0 to 100 */
	progress: number;
	error: string | null;
}

/** The detection models, and their downloads. */
export class Models {
	list = $state.raw<Model[]>([]);
	defaultName = $state('');
	downloads = $state.raw<Record<string, Download>>({});
	loaded = $state(false);
	error = $state('');

	#downloading = $derived(Object.values(this.downloads).some((d) => d.status === 'downloading'));

	/** Leave out the downloads if nobody sees them. Only admins may. */
	constructor(withDownloads = true) {
		$effect(() => {
			// Again when the settings close, where models are added and deleted.
			void settings.tab;
			untrack(() => {
				this.load();
				if (withDownloads) this.#loadDownloads();
			});
		});
		$effect(() => {
			if (this.#downloading) return poll(this.#loadDownloads, 1500);
		});
	}

	load = async () => {
		try {
			const { models, default_model } = await api<ModelList>('/api/models');
			this.list = models;
			this.defaultName = default_model;
			this.loaded = true;
			this.error = '';
		} catch (error) {
			this.error = errorMessage(error);
		}
	};

	#loadDownloads = async () => {
		const before = this.downloads;
		const now = await api<Record<string, Download>>('/api/models/downloads').catch(() => null);
		if (!now) return;
		this.downloads = now;
		const finished = Object.keys(now).some(
			(name) => now[name].status === 'done' && before[name]?.status === 'downloading'
		);
		if (finished) await this.load();
	};

	download = async (name: string) => {
		await api(`/api/models/${name}/download`, { method: 'POST' });
		await this.#loadDownloads();
	};
}

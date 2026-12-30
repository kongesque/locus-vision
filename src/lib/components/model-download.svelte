<script lang="ts">
	import { Action } from '#lib/action.svelte.ts';
	import type { Models } from '#lib/models.svelte.ts';
	import Progress from './progress.svelte';

	/** The download button of a model, then its progress. */
	let { models, name, label }: { models: Models; name: string; label: string } = $props();

	const start = new Action();
	const download = $derived(models.downloads[name]);
	const error = $derived(start.error || (download?.status === 'error' && download.error));
</script>

{#if download?.status === 'downloading'}
	<span class="flex w-36 items-center gap-2 tabular-nums">
		<Progress label="Download of {label}" value={download.progress} />
		{download.progress}%
	</span>
{:else}
	<span class="flex flex-wrap items-center justify-end gap-2">
		{#if error}<span class="text-xs text-danger" role="alert">{error}</span>{/if}
		<button
			class="btn h-8"
			disabled={start.busy}
			aria-label="Download {label}"
			onclick={() => start.run(() => models.download(name))}
		>
			{error ? 'Try again' : 'Download'}
		</button>
	</span>
{/if}

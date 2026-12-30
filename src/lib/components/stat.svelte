<script lang="ts">
	import Progress from './progress.svelte';

	interface Props {
		label: string;
		value: string;
		note?: string;
		/** Adds a bar, 0 to 100 */
		percent?: number;
	}

	let { label, value, note, percent }: Props = $props();
</script>

<div class="min-w-0 bg-surface px-3 py-3.5 sm:px-4">
	<dt class="text-xs text-muted-foreground">{label}</dt>
	<dd class="mt-1 text-lg leading-tight font-semibold tracking-tight wrap-anywhere sm:text-2xl">
		{value}
	</dd>
	{#if percent !== undefined}<dd><Progress class="my-2" {label} value={percent} /></dd>{/if}
	{#if note}<dd class="note mt-1">{note}</dd>{/if}
</div>

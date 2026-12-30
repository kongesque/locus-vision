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

<div class="card">
	<p class="text-xs text-muted-foreground">{label}</p>
	<p class="mt-1 text-2xl font-medium tracking-tight">{value}</p>
	{#if percent !== undefined}<Progress class="my-2" {label} value={percent} />{/if}
	{#if note}<p class="note">{note}</p>{/if}
</div>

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

<div class="pane flex flex-col">
	<dt class={['text-muted-foreground', !note && percent === undefined && 'mb-auto']}>{label}</dt>
	<dd
		class="mt-2 text-xl leading-none font-medium tracking-tight wrap-anywhere proportional-nums sm:text-3xl sm:leading-none"
	>
		{value}
	</dd>
	{#if percent !== undefined}<dd><Progress class="mt-4" {label} value={percent} /></dd>{/if}
	{#if note}<dd class="note mt-2">{note}</dd>{/if}
</div>

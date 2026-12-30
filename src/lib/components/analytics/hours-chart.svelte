<script lang="ts">
	import { formatHour, type PeakHours } from '#lib/analytics.ts';
	import { formatDuration, plural } from '#lib/format.ts';

	let { peak }: { peak: PeakHours } = $props();

	const max = $derived(Math.max(...peak.hours.map((h) => h.count), 1));
</script>

<section class="card">
	<h2 class="section-title mb-3">Visits by hour of the day</h2>
	{#if peak.total_events === 0}
		<p class="text-muted-foreground">No visits in this period</p>
	{:else}
		<ol class="flex h-40 gap-px border-b sm:gap-1">
			{#each peak.hours as { hour, count, avg_dwell } (hour)}
				{const text = $derived(
					`${formatHour(hour)}: ${plural(count, 'visit')}, ${formatDuration(avg_dwell)} on average`
				)}
				<li class="flex flex-1 items-end hover:bg-muted" title={text}>
					<span class="sr-only">{text}</span>
					<span class="block w-full rounded-t-xs bg-accent" style:height="{(count / max) * 100}%"
					></span>
				</li>
			{/each}
		</ol>
		<div class="note mt-1 grid grid-cols-4 tabular-nums" aria-hidden="true">
			{#each [0, 6, 12, 18] as hour (hour)}<span>{formatHour(hour)}</span>{/each}
		</div>
	{/if}
</section>

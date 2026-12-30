<script lang="ts">
	import { formatHour, type PeakHours } from '#lib/analytics.ts';
	import { plural } from '#lib/format.ts';

	let { peak }: { peak: PeakHours } = $props();

	const max = $derived(Math.max(...peak.hours.map((h) => h.count), 1));
</script>

<section class="card bg-surface">
	<div class="row mb-3">
		<h2 class="section-title">Activity by hour</h2>
		<span class="note">Camera server time</span>
	</div>
	{#if peak.total_events === 0}
		<p class="text-muted-foreground">No visits or crossings in this period.</p>
	{:else}
		<div class="grid grid-cols-[auto_minmax(0,1fr)] gap-x-2">
			<div class="note flex flex-col justify-between text-right" aria-hidden="true">
				<span>{max.toLocaleString()}</span>
				<span>0</span>
			</div>
			<ol class="flex h-36 gap-0.5 border-y sm:gap-1" aria-label="Visits and crossings by hour">
				{#each peak.hours as { hour, count } (hour)}
					{const text = $derived(`${formatHour(hour)} · ${plural(count, 'event')}`)}
					<li class="flex min-w-0 flex-1 items-end hover:bg-muted" title={text}>
						<span class="sr-only">{text}</span>
						<span
							class={[
								'block w-full rounded-t-xs',
								hour === peak.peak_hour ? 'bg-accent' : 'bg-accent/60'
							]}
							style:height={`${(count / max) * 100}%`}
						></span>
					</li>
				{/each}
			</ol>
			<div class="note col-start-2 mt-1 grid grid-cols-4" aria-hidden="true">
				{#each [0, 6, 12, 18] as hour (hour)}<span>{formatHour(hour)}</span>{/each}
			</div>
		</div>
	{/if}
</section>

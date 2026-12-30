<script lang="ts">
	import { formatHour, type PeakHours } from '#lib/analytics.ts';
	import { plural } from '#lib/format.ts';

	let { peak }: { peak: PeakHours } = $props();

	const max = $derived(Math.max(...peak.hours.map((h) => h.count), 1));
	const missing = $derived(Math.round(peak.missing * 100));
</script>

<section>
	<div class="row mb-3">
		<h2 class="section-title">Activity by hour</h2>
		<span class="note">Camera server time</span>
	</div>
	{#if peak.total_events === 0}
		<p class="text-muted-foreground">
			{#if missing === 100}
				The camera was not watching in this period.
			{:else}
				No visits or crossings in this period.
				{#if missing > 0}The camera was not watching {missing}% of the time.{/if}
			{/if}
		</p>
	{:else}
		<div class="grid grid-cols-[auto_minmax(0,1fr)] gap-x-2">
			<div class="note flex flex-col justify-between text-right" aria-hidden="true">
				<span>{max.toLocaleString()}</span>
				<span>0</span>
			</div>
			<ol class="flex h-48 gap-0.5 border-y sm:gap-1" aria-label="Visits and crossings by hour">
				{#each peak.hours as { hour, count, missing } (hour)}
					{const gap = $derived(Math.round(missing * 100))}
					{const text = $derived(
						`${formatHour(hour)} · ${plural(count, 'event')}${gap ? ` · not watching ${gap}% of the time` : ''}`
					)}
					<li class="relative flex min-w-0 flex-1 items-end hover:bg-muted" title={text}>
						<span class="sr-only">{text}</span>
						<span class="stripes absolute inset-x-0 top-0" style:height="{gap}%"></span>
						<span
							class={[
								'relative block w-full rounded-t-xs',
								hour === peak.peak_hour ? 'bg-accent' : 'bg-accent/70'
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
		{#if missing > 0}
			<p class="note mt-3 flex items-center gap-2">
				<span class="stripes size-3 shrink-0"></span>
				The camera was not watching {missing}% of the time.
			</p>
		{/if}
	{/if}
</section>

<style>
	.stripes {
		background: repeating-linear-gradient(-45deg, var(--border) 0 2px, transparent 2px 6px);
	}
</style>

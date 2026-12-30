<script lang="ts">
	import { formatHour, type PeakHours, type Usual } from '#lib/analytics.ts';
	import { plural } from '#lib/format.ts';

	interface Props {
		peak: PeakHours;
		/** What is counted */
		what: 'visit' | 'crossing';
		/** For a single day: how many come at other times */
		usual?: Usual;
		/** What `usual` means, in words */
		text?: string;
	}

	let { peak, what, usual, text }: Props = $props();

	const max = $derived(Math.max(...peak.hours.map((h) => h.count), ...(usual?.hours ?? []), 1));
	const missing = $derived(Math.round(peak.missing * 100));
</script>

<section>
	<div class="row mb-3">
		<h2 class="section-title">Activity by hour</h2>
		<span class="note">Camera server time</span>
	</div>
	{#if text}
		<p class={['mb-4', usual?.unusual ? 'font-medium' : 'text-muted-foreground']}>{text}</p>
	{/if}
	{#if peak.total_events === 0 && !usual?.hours}
		<p class="text-muted-foreground">
			{#if missing === 100}
				The camera was not watching in this period.
			{:else}
				No {what}s in this period.
				{#if missing > 0}The camera was not watching {missing}% of the time.{/if}
			{/if}
		</p>
	{:else}
		<div class="grid grid-cols-[auto_minmax(0,1fr)] gap-x-2">
			<div class="note flex flex-col justify-between text-right" aria-hidden="true">
				<span>{max.toLocaleString()}</span>
				<span>0</span>
			</div>
			<ol class="flex h-48 gap-0.5 border-y sm:gap-1" aria-label="{what}s by hour">
				{#each peak.hours as { hour, count, missing } (hour)}
					{const gap = $derived(Math.round(missing * 100))}
					{const normal = $derived(usual?.hours?.[hour])}
					{const label = $derived(
						[
							formatHour(hour),
							hour <= (usual?.until_hour ?? 23) && plural(count, what),
							normal !== undefined && `usually ${Math.round(normal)}`,
							gap > 0 && `not watching ${gap}% of the time`
						]
							.filter(Boolean)
							.join(' · ')
					)}
					<li class="relative flex min-w-0 flex-1 items-end hover:bg-muted" title={label}>
						<span class="sr-only">{label}</span>
						<span class="stripes absolute inset-x-0 top-0" style:height="{gap}%"></span>
						<span
							class={[
								'relative block w-full rounded-t-xs',
								hour === peak.peak_hour ? 'bg-accent' : 'bg-accent/70'
							]}
							style:height={`${(count / max) * 100}%`}
						></span>
						{#if normal}
							<span
								class="absolute inset-x-0 h-0.5 bg-foreground"
								style:bottom="{(normal / max) * 100}%"
							></span>
						{/if}
					</li>
				{/each}
			</ol>
			<div class="note col-start-2 mt-1 grid grid-cols-4" aria-hidden="true">
				{#each [0, 6, 12, 18] as hour (hour)}<span>{formatHour(hour)}</span>{/each}
			</div>
		</div>
		{#if usual?.hours}
			<p class="note mt-3 flex items-center gap-2">
				<span class="h-0.5 w-3 shrink-0 bg-foreground"></span>
				Usual on this weekday
			</p>
		{/if}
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

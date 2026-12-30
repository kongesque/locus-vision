<script lang="ts">
	import type { Zone } from '#lib/types.ts';

	interface Props {
		total: number | undefined;
		zones: Zone[];
		/** By zone ID */
		counts: Record<string, number>;
	}

	let { total, zones, counts }: Props = $props();
</script>

<section class="overflow-hidden rounded-lg border bg-surface" aria-labelledby="count-label">
	<div class="flex items-baseline justify-between gap-3 px-4 py-3">
		<h2 id="count-label" class="section-title">Counted objects</h2>
		<span class="text-2xl leading-none font-semibold tracking-tight">
			{total === undefined ? '—' : total.toLocaleString()}
		</span>
	</div>
	{#if zones.length > 0}
		<dl class="divide-y border-t">
			{#each zones as zone (zone.id)}
				<div class="flex items-baseline justify-between gap-3 px-4 py-2.5">
					<dt class="min-w-0 wrap-anywhere">
						<span
							class="mr-1.5 inline-block size-2 rounded-full"
							style:background-color={zone.color}
						></span>
						{zone.name}
					</dt>
					<dd>{total === undefined ? '—' : (counts[zone.id] ?? 0).toLocaleString()}</dd>
				</div>
			{/each}
		</dl>
	{/if}
</section>

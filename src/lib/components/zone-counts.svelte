<script lang="ts">
	import { plural } from '#lib/format.ts';
	import type { Zone } from '#lib/types.ts';
	import { countsOf } from '#lib/zones.ts';

	interface Props {
		zones: Zone[];
		/** By the ID of a `Count`: of this day for cameras, of the whole video for videos */
		counts: Record<string, number>;
		/** For cameras: how many are in each area at the moment, empty if unknown */
		now?: Record<string, number>;
	}

	let { zones, counts, now }: Props = $props();

	const shown = $derived(
		countsOf(zones).map(({ id, name, color, direction }) => {
			const count = counts[id];
			if (direction) {
				return { id, name, color, value: count, unit: direction, note: now && 'today' };
			}
			if (now) {
				const note = count === undefined ? undefined : `${plural(count, 'visit')} today`;
				return { id, name, color, value: now[id], unit: 'now', note };
			}
			return { id, name, color, value: count, unit: count === 1 ? 'visit' : 'visits' };
		})
	);
	/** The largest number has to fit in its column. */
	const largest = $derived(Math.max(...shown.map(({ value }) => value ?? 0)));
	const size = $derived(
		largest >= 1000 ? `min(3rem, ${150 / largest.toLocaleString().length}cqi)` : undefined
	);
</script>

<dl
	class="grid w-full grid-cols-[repeat(auto-fit,minmax(6rem,1fr))] content-start gap-x-6 gap-y-4 @lg:gap-y-8"
>
	{#each shown as { id, name, color, value, unit, note } (id)}
		<div class="@container flex min-w-0 flex-col">
			<dt class="flex items-center gap-1.5 text-muted-foreground" title={name}>
				{#if color}
					<span class="size-2 shrink-0 rounded-xs" style:background-color={color}></span>
				{/if}
				<span class="truncate">{name}</span>
			</dt>
			<dd
				class={[
					'order-first mb-2 -ml-0.5 text-4xl leading-none font-medium tracking-tight @min-[14rem]:text-5xl @min-[14rem]:leading-none',
					value === undefined && 'text-muted-foreground'
				]}
				style:font-size={size}
			>
				{value?.toLocaleString() ?? '–'}<span class="ml-1.5 text-sm tracking-normal">{unit}</span>
			</dd>
			{#if note}<dd class="text-muted-foreground">{note}</dd>{/if}
		</div>
	{/each}
</dl>

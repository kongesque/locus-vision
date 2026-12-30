<script lang="ts">
	import type { Zone } from '#lib/types.ts';

	interface Props {
		total: number | undefined;
		zones: Zone[];
		/** By zone ID */
		counts: Record<string, number>;
		/** For live cameras: how many are in each zone at the moment, empty if unknown */
		now?: Record<string, number>;
	}

	let { total, zones, counts, now }: Props = $props();
	/** The largest number has to fit in its column. */
	const size = $derived(
		total !== undefined && total >= 1000
			? `min(3rem, ${150 / total.toLocaleString().length}cqi)`
			: undefined
	);
</script>

{#snippet count(label: string, value?: number, color?: string, counted?: number)}
	<div class="@container flex min-w-0 flex-col">
		<dt class="flex items-center gap-1.5 text-muted-foreground" title={label}>
			{#if color}
				<span class="size-2 shrink-0 rounded-xs" style:background-color={color}></span>
			{/if}
			<span class="truncate">{label}</span>
		</dt>
		<dd
			class={[
				'order-first mb-2 -ml-0.5 text-4xl leading-none font-medium tracking-tight @min-[14rem]:text-5xl @min-[14rem]:leading-none',
				value === undefined && 'text-muted-foreground'
			]}
			style:font-size={size}
		>
			{value?.toLocaleString() ?? '–'}{#if counted !== undefined && value !== undefined}
				<span class="ml-1.5 text-sm tracking-normal">now</span>
			{/if}
		</dd>
		{#if counted !== undefined}
			<dd class="text-muted-foreground">{counted.toLocaleString()} counted</dd>
		{/if}
	</div>
{/snippet}

<dl
	class="grid w-full grid-cols-[repeat(auto-fit,minmax(6rem,1fr))] content-start gap-x-6 gap-y-4 @lg:gap-y-8"
>
	{@render count('Counted', total)}
	{#each zones as zone (zone.id)}
		{const counted = $derived(total === undefined ? undefined : (counts[zone.id] ?? 0))}
		{#if now && zone.type === 'polygon'}
			{@render count(zone.name, now[zone.id], zone.color, counted)}
		{:else}
			{@render count(zone.name, counted, zone.color)}
		{/if}
	{/each}
</dl>

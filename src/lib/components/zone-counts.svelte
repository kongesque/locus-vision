<script lang="ts">
	import type { Zone } from '#lib/types.ts';

	interface Props {
		total: number | undefined;
		zones: Zone[];
		/** By zone ID */
		counts: Record<string, number>;
		/** Objects that are in a zone at the moment, for live cameras */
		now?: Record<string, number>;
	}

	let { total, zones, counts, now }: Props = $props();
	// Size the whole row for its largest count, including thousands separators.
	const size = $derived(
		total !== undefined && total >= 1000
			? `min(3rem, ${150 / total.toLocaleString().length}cqi)`
			: undefined
	);
</script>

{#snippet count(label: string, value: number, color?: string, inside?: number)}
	{const number = $derived(total === undefined ? '–' : (inside ?? value).toLocaleString())}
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
				total === undefined && 'text-muted-foreground'
			]}
			style:font-size={size}
		>
			{number}{#if inside !== undefined}
				<span class="ml-1.5 text-sm tracking-normal">now</span>
			{/if}
		</dd>
		{#if inside !== undefined}
			<dd class="text-muted-foreground">{value.toLocaleString()} counted</dd>
		{/if}
	</div>
{/snippet}

<dl
	class="grid w-full grid-cols-[repeat(auto-fit,minmax(6rem,1fr))] content-start gap-x-6 gap-y-4 @lg:gap-y-8"
>
	{@render count('Counted', total ?? 0)}
	{#each zones as zone (zone.id)}
		{@render count(zone.name, counts[zone.id] ?? 0, zone.color, now?.[zone.id])}
	{/each}
</dl>

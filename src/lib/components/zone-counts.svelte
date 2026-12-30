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

	let { total, zones, counts, now = {} }: Props = $props();
</script>

{#snippet count(label: string, value: number, color?: string, inside?: number)}
	<div class="flex min-w-0 flex-col-reverse justify-end gap-2">
		<dt class="flex flex-wrap items-center gap-x-1.5 text-muted-foreground" title={label}>
			<span class="flex min-w-0 items-center gap-1.5">
				{#if color}
					<span class="size-2 shrink-0 rounded-xs" style:background-color={color}></span>
				{/if}
				<span class="truncate">{label}</span>
			</span>
			{#if inside !== undefined}
				<span class={['shrink-0', inside > 0 && 'text-foreground']}>{inside} now</span>
			{/if}
		</dt>
		<dd
			class={[
				'-ml-0.5 text-4xl leading-none font-medium tracking-tight proportional-nums @lg:text-5xl @lg:leading-none',
				total === undefined && 'text-muted-foreground'
			]}
		>
			{total === undefined ? '–' : value.toLocaleString()}
		</dd>
	</div>
{/snippet}

<dl
	class="grid w-full grid-cols-[repeat(auto-fit,minmax(6rem,1fr))] content-start gap-x-6 gap-y-4 @lg:gap-y-8"
>
	{@render count('Counted', total ?? 0)}
	{#each zones as zone (zone.id)}
		{@render count(zone.name, counts[zone.id] ?? 0, zone.color, now[zone.id])}
	{/each}
</dl>

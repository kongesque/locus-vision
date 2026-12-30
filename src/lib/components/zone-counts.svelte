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

{#snippet count(label: string, value: number, color?: string)}
	<div class="flex min-w-0 flex-col-reverse gap-2">
		<dt class="truncate text-muted-foreground" title={label}>
			{#if color}
				<span class="mr-1 inline-block size-2 rounded-xs" style:background-color={color}></span>
			{/if}
			{label}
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
		{@render count(zone.name, counts[zone.id] ?? 0, zone.color)}
	{/each}
</dl>

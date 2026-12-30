<script lang="ts">
	import type { Box, Zone } from '#lib/types.ts';

	interface Props {
		boxes: Box[];
		zones: Zone[];
		/** Size of the picture */
		width: number;
		height: number;
		/** Without names, for small tiles */
		small?: boolean;
	}

	let { boxes, zones, width, height, small = false }: Props = $props();

	const COLORS = { seen: '#d4d4d4', counted: '#7fc5a1', inside: '#ebb05a' };
	const TEXT_PX = 12;

	let shownWidth = $state(0);
	let shownHeight = $state(0);
	/** Units of the picture for one pixel on the screen */
	const unit = $derived(Math.max(width / shownWidth, height / shownHeight) || 1);

	function text(box: Box): string {
		return box.seconds > 0 ? `${box.label} ${box.seconds}s` : box.label;
	}
</script>

<!-- Fits like the picture below it, which has "object-contain". -->
<div class="absolute inset-0" bind:clientWidth={shownWidth} bind:clientHeight={shownHeight}>
	<svg class="size-full" viewBox="0 0 {width} {height}" aria-hidden="true">
		{#each zones as zone (zone.id)}
			{const points = $derived(zone.points.map((p) => `${p.x * width},${p.y * height}`).join(' '))}
			{#if zone.type === 'line'}
				<polyline {points} fill="none" stroke={zone.color} stroke-width={2 * unit} />
			{:else}
				<polygon
					{points}
					fill={zone.color}
					fill-opacity="0.1"
					stroke={zone.color}
					stroke-width={1.5 * unit}
				/>
			{/if}
		{/each}
		{#each boxes as box (box.id)}
			{const x = $derived(box.x * width)}
			{const y = $derived(box.y * height)}
			<rect
				{x}
				{y}
				width={box.w * width}
				height={box.h * height}
				rx={2 * unit}
				fill="none"
				stroke={COLORS[box.state]}
				stroke-width={1.5 * unit}
			/>
			{#if !small}
				<text
					{x}
					y={Math.max(y - 5 * unit, TEXT_PX * unit)}
					font-size={TEXT_PX * unit}
					font-weight="600"
					fill={COLORS[box.state]}
					stroke="#000"
					stroke-opacity="0.7"
					stroke-width={3 * unit}
					paint-order="stroke"
					stroke-linejoin="round"
				>
					{text(box)}
				</text>
			{/if}
		{/each}
	</svg>
</div>

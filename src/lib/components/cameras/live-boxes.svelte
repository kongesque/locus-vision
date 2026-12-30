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

	const COLORS = { seen: '#fff', counted: '#5fd39a', inside: '#ffb938' };

	const percent = (part: number) => `${part * 100}%`;

	/** All boxes in one path */
	function outline(boxes: Box[]): string {
		return boxes.map(({ x, y, w, h }) => `M${x} ${y}h${w}v${h}h${-w}z`).join('');
	}
</script>

<!-- As large as the picture below it, which has "object-contain". -->
<div class="[container-type:size] absolute inset-0 grid place-items-center" aria-hidden="true">
	<div
		class="relative"
		style:width="min(100cqw, {width / height} * 100cqh)"
		style:aspect-ratio={width / height}
	>
		<svg class="absolute size-full" viewBox="0 0 1 1" preserveAspectRatio="none" fill="none">
			{#each zones as zone (zone.id)}
				<path
					d="M{zone.points.map((p) => `${p.x} ${p.y}`).join('L')}{zone.type === 'line' ? '' : 'z'}"
					fill={zone.type === 'line' ? 'none' : zone.color}
					fill-opacity="0.08"
					stroke={zone.color}
					stroke-width={small ? 1.5 : 2}
				/>
			{/each}
			<!-- The dark line makes the boxes visible on bright pictures. -->
			<path d={outline(boxes)} stroke="#000" stroke-opacity="0.45" stroke-width="3.5" />
			{#each Object.entries(COLORS) as [state, color] (state)}
				<path
					d={outline(boxes.filter((box) => box.state === state))}
					stroke={color}
					stroke-width="1.5"
				/>
			{/each}
		</svg>
		{#if !small}
			{#each boxes as box (box.id)}
				<span style:left={percent(box.x)} style:top={percent(Math.max(box.y, 0.04))}>
					{box.label}{box.seconds > 0 ? ` ${box.seconds}s` : ''}
				</span>
			{/each}
		{/if}
	</div>
</div>

<style>
	path {
		vector-effect: non-scaling-stroke;
		stroke-linejoin: round;
	}
	span {
		position: absolute;
		margin: -20px 0 0 -2px;
		border-radius: 2px;
		background: rgb(0 0 0 / 0.66);
		padding: 0 4px;
		color: #fff;
		font-size: 11px;
		font-weight: 500;
		line-height: 16px;
		white-space: nowrap;
	}
</style>

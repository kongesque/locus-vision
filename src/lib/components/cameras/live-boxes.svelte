<script lang="ts">
	import type { Box, Zone } from '#lib/types.ts';
	import { sides } from '#lib/zones.ts';

	interface Props {
		boxes: Box[];
		zones: Zone[];
		/** Size of the picture */
		width: number;
		height: number;
		/** Without names, for small tiles */
		small?: boolean;
		/** Write "In" and "Out" next to lines. */
		directions?: boolean;
	}

	let { boxes, zones, width, height, small = false, directions = false }: Props = $props();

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
		<svg
			class="absolute size-full [&_path]:[stroke-linejoin:round] [&_path]:[vector-effect:non-scaling-stroke]"
			viewBox="0 0 1 1"
			preserveAspectRatio="none"
			fill="none"
		>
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
		{#if directions}
			{#each zones.filter((zone) => zone.type === 'line') as zone (zone.id)}
				{#each sides(zone.points, width, height) as side (side.name)}
					<span
						class="absolute -translate-1/2 rounded-sm bg-black/75 px-1.5 font-medium text-white"
						style:left="calc({percent(side.x)} + {side.dx * 24}px)"
						style:top="calc({percent(side.y)} + {side.dy * 24}px)"
					>
						{side.name}
					</span>
				{/each}
			{/each}
		{/if}
		{#if !small}
			{#each boxes as box (box.id)}
				<span
					class="absolute -mt-5 -ml-0.5 rounded-xs bg-black/66 px-1 text-[11px] leading-4 font-medium whitespace-nowrap text-white @max-[40rem]:hidden"
					style:left={percent(box.x)}
					style:top={percent(Math.max(box.y, 0.04))}
				>
					{box.label}{box.seconds > 0 ? ` ${box.seconds}s` : ''}
				</span>
			{/each}
		{/if}
	</div>
</div>

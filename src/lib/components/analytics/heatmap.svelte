<script lang="ts">
	import type { HeatmapGrid } from '#lib/analytics.ts';
	import type { Zone } from '#lib/types.ts';

	let { grid, zones }: { grid: HeatmapGrid; zones: Zone[] } = $props();

	let canvas = $state<HTMLCanvasElement>();

	/** One pixel for each cell. The browser makes it smooth when it enlarges the canvas. */
	$effect(() => {
		if (!canvas) return;
		const context = canvas.getContext('2d')!;
		const max = Math.max(...grid.points.map((p) => p.count));
		canvas.width = grid.columns;
		canvas.height = grid.rows;
		context.fillStyle = 'rgb(255 140 40)';
		for (const { x, y, count } of grid.points) {
			// The root keeps places visible that are much less busy than the busiest one.
			context.globalAlpha = Math.sqrt(count / max);
			context.fillRect(x, y, 1, 1);
		}
	});
</script>

<section class="card self-start">
	<h2 class="section-title mb-3">Where objects were seen</h2>
	{#if grid.points.length > 0}
		<div
			class="screen relative aspect-video"
			role="img"
			aria-label="Heatmap of object positions in the camera picture"
		>
			<canvas bind:this={canvas} class="absolute inset-0 size-full"></canvas>
			<svg viewBox="0 0 1 1" preserveAspectRatio="none" class="absolute inset-0 size-full">
				{#each zones as zone (zone.id)}
					{const points = $derived(zone.points.map((p) => `${p.x},${p.y}`).join(' '))}
					<svelte:element
						this={zone.type === 'line' ? 'polyline' : 'polygon'}
						{points}
						fill="none"
						stroke={zone.color}
						stroke-width="2"
						vector-effect="non-scaling-stroke"
					/>
				{/each}
			</svg>
		</div>
		<p class="note mt-2">The outlines are the zones of the camera.</p>
	{:else}
		<p class="text-muted-foreground">No objects in this period</p>
	{/if}
</section>

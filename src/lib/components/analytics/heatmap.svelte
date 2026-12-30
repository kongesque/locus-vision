<script lang="ts">
	import { drawSpots } from '$lib/heatmap';
	import type { Point, Zone } from '$lib/types';

	let { points, zones }: { points: Point[]; zones: Zone[] } = $props();

	const WIDTH = 960;
	const HEIGHT = 540;

	let canvas = $state<HTMLCanvasElement>();

	$effect(() => {
		if (!canvas) return;
		canvas.getContext('2d')!.clearRect(0, 0, WIDTH, HEIGHT);
		// The more points, the weaker each one, so that busy places still stand out.
		drawSpots(canvas, points, Math.min(0.5, Math.max(0.02, 100 / points.length)));
	});
</script>

<section class="card">
	<h2 class="section-title mb-3">Where objects were seen</h2>
	<div
		class="screen relative grid aspect-video place-items-center"
		role="img"
		aria-label="Heatmap of object positions in the camera picture"
	>
		<canvas bind:this={canvas} width={WIDTH} height={HEIGHT} class="absolute inset-0 size-full"
		></canvas>
		<svg viewBox="0 0 {WIDTH} {HEIGHT}" class="absolute inset-0 size-full">
			{#each zones as zone (zone.id)}
				{@const corners = zone.points.map((p) => `${p.x * WIDTH},${p.y * HEIGHT}`).join(' ')}
				{#if zone.type === 'line'}
					<polyline points={corners} stroke={zone.color} stroke-width="3" />
				{:else}
					<polygon points={corners} fill="none" stroke={zone.color} stroke-width="3" />
				{/if}
			{/each}
		</svg>
		{#if points.length === 0}<p class="relative">No positions in this period</p>{/if}
	</div>
	<p class="note mt-2">The outlines are the zones of the camera.</p>
</section>

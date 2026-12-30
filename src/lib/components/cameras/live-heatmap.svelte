<script lang="ts">
	import { drawSpots, fade } from '#lib/heatmap.ts';
	import type { Point } from '#lib/types.ts';

	/** `points` are the positions of the last update. Older ones slowly disappear. */
	let { points, width, height }: { points: Point[]; width: number; height: number } = $props();

	let canvas = $state<HTMLCanvasElement>();

	$effect(() => {
		if (!canvas) return;
		fade(canvas, 0.08);
		drawSpots(canvas, points, 0.4);
	});
</script>

<canvas
	bind:this={canvas}
	{width}
	{height}
	class="pointer-events-none absolute inset-0 size-full object-contain"
	aria-hidden="true"
></canvas>

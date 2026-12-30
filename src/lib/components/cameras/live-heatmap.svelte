<script module lang="ts">
	import type { Point } from '#lib/types.ts';

	let spot: HTMLCanvasElement | undefined;

	/** One soft spot, drawn once. Copying it is much faster than a gradient for each point. */
	function getSpot(): HTMLCanvasElement {
		if (spot) return spot;
		spot = document.createElement('canvas');
		spot.width = spot.height = 64;
		const context = spot.getContext('2d')!;
		const gradient = context.createRadialGradient(32, 32, 0, 32, 32, 32);
		gradient.addColorStop(0, 'rgb(255 120 0 / 1)');
		gradient.addColorStop(1, 'rgb(255 120 0 / 0)');
		context.fillStyle = gradient;
		context.fillRect(0, 0, 64, 64);
		return spot;
	}

	function drawSpots(canvas: HTMLCanvasElement, points: Point[], opacity: number): void {
		const context = canvas.getContext('2d')!;
		const size = canvas.width / 12;
		context.globalAlpha = opacity;
		for (const { x, y } of points) {
			context.drawImage(
				getSpot(),
				x * canvas.width - size / 2,
				y * canvas.height - size / 2,
				size,
				size
			);
		}
		context.globalAlpha = 1;
	}

	/** Makes everything drawn so far weaker. */
	function fade(canvas: HTMLCanvasElement, amount: number): void {
		const context = canvas.getContext('2d')!;
		context.globalCompositeOperation = 'destination-out';
		context.fillStyle = `rgb(0 0 0 / ${amount})`;
		context.fillRect(0, 0, canvas.width, canvas.height);
		context.globalCompositeOperation = 'source-over';
	}
</script>

<script lang="ts">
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

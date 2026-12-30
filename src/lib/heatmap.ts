import type { Point } from './types.ts';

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

export function drawSpots(canvas: HTMLCanvasElement, points: Point[], opacity: number): void {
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
export function fade(canvas: HTMLCanvasElement, amount: number): void {
	const context = canvas.getContext('2d')!;
	context.globalCompositeOperation = 'destination-out';
	context.fillStyle = `rgb(0 0 0 / ${amount})`;
	context.fillRect(0, 0, canvas.width, canvas.height);
	context.globalCompositeOperation = 'source-over';
}

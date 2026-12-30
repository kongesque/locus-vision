<script lang="ts">
	import { pageVisible } from '#lib/visibility.ts';
	import { untrack } from 'svelte';

	interface Props {
		/** API path of an MJPEG stream */
		path: string;
		alt: string;
		/** Try again after an error */
		retry?: boolean;
		/** Size of the picture, 0 until it is known */
		width?: number;
		height?: number;
	}

	let { path, alt, retry = true, width = $bindable(0), height = $bindable(0) }: Props = $props();

	const RETRY_MS = 5000;
	const FIRST_FRAME_MS = 22_000;

	let image = $state<HTMLImageElement>();
	let phase = $state<'connecting' | 'playing' | 'failed'>('connecting');
	let attempt = $state(0);

	/** Open while the component is shown and the page is visible. Closing needs an empty src. */
	$effect(() => {
		if (!image || !pageVisible()) return;
		const element = image;
		const separator = path.includes('?') ? '&' : '?';
		phase = 'connecting';
		element.src = `${path}${separator}attempt=${attempt}`;

		let retryTimer: ReturnType<typeof setTimeout> | undefined;
		const deadline = performance.now() + FIRST_FRAME_MS;

		function fail() {
			clearInterval(sizeTimer);
			element.onerror = null;
			element.src = '';
			phase = 'failed';
			if (retry) retryTimer = setTimeout(reconnect, RETRY_MS);
		}

		// An empty multipart response can end without firing an image error.
		const sizeTimer = setInterval(() => {
			if (element.naturalWidth) {
				width = element.naturalWidth;
				height = element.naturalHeight;
				phase = 'playing';
				clearInterval(sizeTimer);
			} else if (element.complete || performance.now() >= deadline) fail();
		}, 200);
		element.onerror = fail;

		return () => {
			clearInterval(sizeTimer);
			clearTimeout(retryTimer);
			element.onerror = null;
			element.src = '';
		};
	});

	export function reconnect() {
		attempt = untrack(() => attempt) + 1;
	}
</script>

<div class="absolute inset-0 grid place-items-center rounded-[inherit]">
	<img
		bind:this={image}
		{alt}
		class={[
			'absolute inset-0 size-full rounded-[inherit] object-contain',
			phase !== 'playing' && 'invisible'
		]}
	/>
	{#if phase !== 'playing'}
		<p class="p-4 text-center" role="status">
			{phase === 'connecting' ? 'Connecting' : 'No picture from the camera'}
		</p>
	{/if}
</div>

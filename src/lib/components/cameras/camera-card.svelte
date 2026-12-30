<script lang="ts">
	import type { Camera } from '#lib/types.ts';
	import Status from '../status.svelte';
	import LivePicture from './live-picture.svelte';

	interface Props {
		camera: Camera;
		/** Undefined when the camera is not running */
		fps?: number;
		/** Show the live picture. Browsers only open a few streams at the same time. */
		live: boolean;
	}

	let { camera, fps, live }: Props = $props();

	let tile = $state<HTMLElement>();
	let visible = $state(false);

	$effect(() => {
		if (!tile || !live) return;
		const observer = new IntersectionObserver(([entry]) => (visible = entry.isIntersecting));
		observer.observe(tile);
		return () => observer.disconnect();
	});
</script>

<a
	href="/livestream/{camera.id}"
	class="group grid min-w-0 overflow-hidden rounded-xl border bg-surface transition-colors hover:border-input"
>
	<div
		bind:this={tile}
		class="relative grid aspect-video place-items-center bg-black px-4 text-center text-neutral-400"
	>
		{#if live && visible}
			<LivePicture path="/api/livestream/{camera.id}/video" alt="" />
		{:else if !live}
			<p>Open camera to watch live</p>
		{/if}
	</div>
	<div
		class="flex min-w-0 flex-wrap items-center justify-between gap-x-3 gap-y-1 border-t px-3 py-2.5"
	>
		<span class="min-w-0 font-medium wrap-anywhere">{camera.name}</span>
		{#if fps}
			<Status kind="success">Live · {fps.toFixed(1)} fps</Status>
		{:else if fps === 0}
			<Status kind="warning">Connecting</Status>
		{:else}
			<Status kind="neutral">Starting</Status>
		{/if}
	</div>
</a>

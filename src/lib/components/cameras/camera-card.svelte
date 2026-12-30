<script lang="ts">
	import type { Camera } from '$lib/types';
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
</script>

<a href="/livestream/{camera.id}" class="group grid gap-2 rounded-md">
	<div class="screen relative grid aspect-video place-items-center">
		{#if live}
			<LivePicture path="/api/livestream/{camera.id}/video" alt={camera.name} />
		{:else}
			<p>Open the camera to watch it</p>
		{/if}
	</div>
	<div class="flex items-center justify-between gap-2">
		<span class="truncate font-medium group-hover:underline">{camera.name}</span>
		{#if fps}
			<Status kind="success">{fps.toFixed(1)} fps</Status>
		{:else if fps === 0}
			<Status kind="warning">Connecting</Status>
		{/if}
	</div>
</a>

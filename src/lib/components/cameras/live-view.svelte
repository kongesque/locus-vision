<script lang="ts">
	import type { Point } from '$lib/types';
	import { onMount } from 'svelte';
	import LiveHeatmap from './live-heatmap.svelte';
	import LivePicture from './live-picture.svelte';

	interface Props {
		cameraId: string;
		name: string;
		points: Point[];
		width: number;
		height: number;
	}

	let { cameraId, name, points, width = $bindable(), height = $bindable() }: Props = $props();

	let screen = $state<HTMLElement>();
	let picture = $state<LivePicture>();
	let showHeatmap = $state(false);
	let canFullscreen = $state(false);

	onMount(() => {
		canFullscreen = document.fullscreenEnabled;
	});

	export function reconnect() {
		picture?.reconnect();
	}
</script>

<div class="grid gap-2">
	<div
		bind:this={screen}
		class="screen relative aspect-video"
		style:aspect-ratio={width ? `${width} / ${height}` : undefined}
	>
		<LivePicture
			bind:this={picture}
			path="/api/livestream/{cameraId}/video"
			alt="Live picture of {name}"
			bind:width
			bind:height
		/>
		{#if showHeatmap && width}
			<LiveHeatmap {points} {width} {height} />
		{/if}
	</div>
	<div class="row">
		<label class="check">
			<input type="checkbox" bind:checked={showHeatmap} />
			Heatmap
		</label>
		{#if canFullscreen}
			<button class="btn" onclick={() => screen?.requestFullscreen()}>Full screen</button>
		{/if}
	</div>
</div>

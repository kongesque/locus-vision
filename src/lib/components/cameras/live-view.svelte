<script lang="ts">
	import Icon from '#lib/components/icon.svelte';
	import type { Point } from '#lib/types.ts';
	import LiveHeatmap from './live-heatmap.svelte';
	import LivePicture from './live-picture.svelte';

	interface Props {
		cameraId: string;
		name: string;
		/** Facts about the picture, shown below it */
		details: string;
		/** Where objects are now */
		points: Point[];
		width: number;
		height: number;
	}

	let {
		cameraId,
		name,
		details,
		points,
		width = $bindable(),
		height = $bindable()
	}: Props = $props();

	let screen = $state<HTMLElement>();
	let picture = $state<LivePicture>();
	let showHeatmap = $state(false);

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
		<p class="note">{details}</p>
		<div class="flex">
			<button
				class={['btn btn-quiet', showHeatmap && 'bg-muted text-foreground']}
				aria-pressed={showHeatmap}
				onclick={() => (showHeatmap = !showHeatmap)}
			>
				<Icon name="flame" />Heatmap
			</button>
			{#if document.fullscreenEnabled}
				<button class="btn btn-quiet" onclick={() => screen?.requestFullscreen()}>
					<Icon name="maximize" />Full screen
				</button>
			{/if}
		</div>
	</div>
</div>

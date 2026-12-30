<script lang="ts">
	import Icon from '#lib/components/icon.svelte';
	import type { Live } from '#lib/live.svelte.ts';
	import type { Zone } from '#lib/types.ts';
	import LiveHeatmap from './live-heatmap.svelte';
	import LivePicture from './live-picture.svelte';

	interface Props {
		live: Live;
		name: string;
		zones: Zone[];
		/** Facts about the picture, shown below it */
		details: string;
		width: number;
		height: number;
	}

	let { live, name, zones, details, width = $bindable(), height = $bindable() }: Props = $props();

	let screen = $state<HTMLElement>();
	let showHeatmap = $state(false);
</script>

<div class="grid gap-2">
	<div bind:this={screen} class="screen relative aspect-video">
		<LivePicture {live} alt="Live picture of {name}" {zones} bind:width bind:height />
		{#if showHeatmap && width}
			<LiveHeatmap points={live.points} {width} {height} />
		{/if}
	</div>
	<div class="row">
		<p class="note wrap-anywhere">{details}</p>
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

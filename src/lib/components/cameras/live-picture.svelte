<script lang="ts">
	import { formatSince } from '#lib/format.ts';
	import type { Live } from '#lib/live.svelte.ts';
	import type { Zone } from '#lib/types.ts';
	import LiveBoxes from './live-boxes.svelte';

	interface Props {
		live: Live;
		alt: string;
		/** Drawn on the picture, together with the objects */
		zones?: Zone[];
		/** Without the names of the objects */
		small?: boolean;
		/** For counting by hand: without the objects, with the directions of lines */
		byHand?: boolean;
		/** Size of the picture, 0 until it is known */
		width?: number;
		height?: number;
	}

	let {
		live,
		alt,
		zones = [],
		small,
		byHand,
		width = $bindable(0),
		height = $bindable(0)
	}: Props = $props();

	const playing = $derived(live.state === 'live' && live.picture);

	let image = $state<HTMLImageElement>();

	function onload() {
		if (!image) return; // the page was left
		width = image.naturalWidth;
		height = image.naturalHeight;
		live.shown();
	}
</script>

<div class="absolute inset-0 grid place-items-center overflow-hidden rounded-[inherit]">
	{#if live.picture}
		<img
			bind:this={image}
			src={live.picture}
			{alt}
			class={[
				'absolute inset-0 size-full object-contain transition-opacity',
				!playing && 'opacity-40 delay-2000'
			]}
			{onload}
			onerror={live.shown}
		/>
	{/if}
	{#if live.picture && width}
		<LiveBoxes
			boxes={playing && !byHand ? live.boxes : []}
			{zones}
			{width}
			{height}
			{small}
			directions={byHand}
		/>
	{/if}
	{#if !playing}
		<!-- Later if there is a picture, so that nothing blinks when the network is gone for a moment. -->
		<p
			class={[
				'relative mx-3 max-w-72 rounded-md bg-black/75 px-3 py-1.5 text-center text-balance wrap-anywhere text-neutral-200',
				live.picture && 'transition-opacity delay-2000 starting:opacity-0'
			]}
			role="status"
		>
			{#if live.state === 'offline'}
				{live.message}
				{#if live.retrying}
					<span class="block text-xs">
						{small && live.since ? `Offline since ${formatSince(live.since)}. ` : ''}Retrying
						automatically.
					</span>
				{/if}
			{:else}
				Connecting
			{/if}
		</p>
	{/if}
</div>

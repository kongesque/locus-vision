<script lang="ts">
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
		/** Size of the picture, 0 until it is known */
		width?: number;
		height?: number;
	}

	let {
		live,
		alt,
		zones = [],
		small,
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
				!playing && 'opacity-40'
			]}
			{onload}
			onerror={live.shown}
		/>
	{/if}
	{#if playing && width}
		<LiveBoxes boxes={live.boxes} {zones} {width} {height} {small} />
	{/if}
	{#if !playing}
		<p
			class="relative mx-3 rounded-md bg-black/75 px-3 py-1.5 text-center wrap-anywhere text-neutral-200"
			role="status"
		>
			{#if live.state === 'offline'}
				{live.message}
				{#if live.retrying}<span class="block text-xs">Retrying automatically.</span>{/if}
			{:else}
				Connecting
			{/if}
		</p>
	{/if}
</div>

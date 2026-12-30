<script lang="ts">
	import type { Live } from '#lib/live.svelte.ts';

	interface Props {
		live: Live;
		alt: string;
		/** Size of the picture, 0 until it is known */
		width?: number;
		height?: number;
	}

	let { live, alt, width = $bindable(0), height = $bindable(0) }: Props = $props();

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
	{#if !playing}
		<p
			class="relative mx-3 rounded-md bg-black/75 px-3 py-1.5 text-center wrap-anywhere text-neutral-200"
			role="status"
		>
			{live.state === 'offline' ? live.message : 'Connecting'}
		</p>
	{/if}
</div>

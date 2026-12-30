<script lang="ts">
	interface Props {
		file: File;
		/** Size of the picture, 0 until it is known */
		width: number;
		height: number;
	}

	let { file, width = $bindable(), height = $bindable() }: Props = $props();

	let video = $state<HTMLVideoElement>();
	let failed = $state(false);

	$effect(() => {
		if (!video) return;
		const element = video;
		const url = URL.createObjectURL(file);
		failed = false;
		element.src = url;
		return () => {
			element.removeAttribute('src');
			element.load();
			URL.revokeObjectURL(url);
		};
	});

	/** Without a size there is nothing to draw on, so a video the browser cannot play gets 16:9. */
	function useDefaultSize() {
		failed = true;
		width = 16;
		height = 9;
	}
</script>

<video
	bind:this={video}
	class={['absolute inset-0 size-full rounded-xl', failed && 'invisible']}
	muted
	loop
	autoplay
	playsinline
	onloadedmetadata={(e) => {
		width = e.currentTarget.videoWidth;
		height = e.currentTarget.videoHeight;
	}}
	onerror={useDefaultSize}
></video>
{#if failed}
	<p class="absolute inset-0 grid place-items-center p-4 text-center">
		This browser cannot show the video, but the server may be able to process it.
	</p>
{/if}

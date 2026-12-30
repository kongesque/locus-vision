<script lang="ts">
	interface Props {
		file: File;
		failed: boolean;
		/** Size of the picture, 0 until it is known */
		width: number;
		height: number;
	}

	let { file, failed = $bindable(), width = $bindable(), height = $bindable() }: Props = $props();

	let video = $state<HTMLVideoElement>();

	$effect(() => {
		if (!video) return;
		const element = video;
		const url = URL.createObjectURL(file);
		failed = false;
		width = height = 0;
		element.src = url;
		return () => {
			element.removeAttribute('src');
			element.load();
			URL.revokeObjectURL(url);
		};
	});
</script>

<video
	bind:this={video}
	class={['absolute inset-0 size-full', failed && 'invisible']}
	muted
	loop
	autoplay
	playsinline
	onloadeddata={(e) => {
		width = e.currentTarget.videoWidth;
		height = e.currentTarget.videoHeight;
	}}
	onerror={() => {
		failed = true;
		width = height = 0;
	}}
></video>
{#if failed}
	<p role="status" class="absolute inset-0 grid place-items-center p-4 text-center">
		This browser can’t preview the video. The server may still be able to process it.
	</p>
{/if}

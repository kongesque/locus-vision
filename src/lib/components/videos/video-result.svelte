<script lang="ts">
	import type { VideoTask } from '#lib/types.ts';
	import Timeline from './timeline.svelte';

	let { task }: { task: VideoTask } = $props();

	let video = $state<HTMLVideoElement>();
	let time = $state(0);
	let duration = $state(0);
	let failed = $state(false);

	/** Stops the download when the page is left. */
	$effect(() => {
		if (!video) return;
		const element = video;
		element.src = `/api/videos/${task.id}/result`;
		return () => {
			element.removeAttribute('src');
			element.load();
		};
	});

	function seek(seconds: number) {
		if (video) video.currentTime = seconds;
	}
</script>

{#if failed}
	<p class="notice notice-danger m-4 md:mx-5" role="alert">The video could not be played.</p>
{/if}
<video
	bind:this={video}
	bind:currentTime={time}
	bind:duration
	class="screen aspect-video min-h-0 w-full max-lg:max-h-[70dvh]"
	controls
	playsinline
	preload="metadata"
	poster="/api/videos/{task.id}/thumbnail"
	onerror={() => (failed = true)}
></video>
<Timeline taskId={task.id} {time} duration={duration || 0} onseek={seek} />

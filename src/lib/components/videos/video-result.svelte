<script lang="ts">
	import type { Snippet } from 'svelte';
	import type { VideoTask } from '#lib/types.ts';
	import Timeline from './timeline.svelte';

	let { task, summary }: { task: VideoTask; summary: Snippet } = $props();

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
	<p class="notice notice-danger" role="alert">The video could not be played.</p>
{/if}
<div class="grid grid-cols-1 items-start gap-5 lg:grid-cols-[minmax(0,1fr)_19rem] xl:gap-6">
	<video
		bind:this={video}
		bind:currentTime={time}
		bind:duration
		class="screen aspect-video max-h-[70dvh] w-full"
		controls
		playsinline
		preload="metadata"
		poster="/api/videos/{task.id}/thumbnail"
		onerror={() => (failed = true)}
	></video>
	<div class="grid min-w-0 content-start gap-3 lg:col-start-2 lg:row-span-2 lg:row-start-1">
		{@render summary()}
	</div>
	<Timeline taskId={task.id} {time} duration={duration || 0} onseek={seek} />
</div>

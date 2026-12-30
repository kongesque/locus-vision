<script lang="ts">
	import { goto } from '$app/navigation';
	import { isVideo, pending, setPendingVideos } from '$lib/pending-videos.svelte';

	let { onerror }: { onerror: (message: string) => void } = $props();

	let input = $state<HTMLInputElement>();
	let dragging = $state(false);

	function choose(files: FileList | null | undefined) {
		const videos = [...(files ?? [])].filter(isVideo);
		if (videos.length === 0) {
			if (files?.length) onerror('These files are not videos.');
			return;
		}
		setPendingVideos(videos);
		goto(`/create/${pending.videos[0].id}`);
	}

	function hasFiles(e: DragEvent): boolean {
		return !!e.dataTransfer?.types.includes('Files');
	}
</script>

<svelte:window
	ondragover={(e) => {
		if (!hasFiles(e)) return;
		e.preventDefault();
		dragging = true;
	}}
	ondragleave={(e) => {
		if (!e.relatedTarget) dragging = false;
	}}
	ondrop={(e) => {
		if (!hasFiles(e)) return;
		e.preventDefault();
		dragging = false;
		choose(e.dataTransfer?.files);
	}}
/>

<input
	bind:this={input}
	type="file"
	accept="video/*,.mkv,.ts,.flv"
	multiple
	hidden
	onchange={() => {
		choose(input?.files);
		input!.value = '';
	}}
/>
<button class="btn btn-primary" onclick={() => input?.click()}>Upload videos</button>

{#if dragging}
	<div
		class="pointer-events-none fixed inset-4 z-20 grid place-items-center rounded-md border-2 border-dashed border-primary bg-background/90"
	>
		Drop the videos here
	</div>
{/if}

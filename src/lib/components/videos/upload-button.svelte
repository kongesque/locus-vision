<script lang="ts">
	import { goto } from '$app/navigation';
	import { chosen, isVideo } from '#lib/chosen-videos.svelte.ts';
	import Icon from '#lib/components/icon.svelte';

	let { onerror }: { onerror: (message: string) => void } = $props();

	let input = $state<HTMLInputElement>();
	let dragging = $state(false);

	function choose(files: FileList | null | undefined) {
		const videos = [...(files ?? [])].filter(isVideo);
		if (videos.length === 0) {
			if (files?.length) onerror('These files are not videos.');
			return;
		}
		chosen.files = videos;
		goto('/create/videos');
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
<button class="btn btn-quiet" onclick={() => input?.click()}>
	<Icon name="plus" />Upload videos
</button>

{#if dragging}
	<div
		class="pointer-events-none fixed inset-4 z-20 grid place-items-center rounded-lg border border-dashed border-foreground bg-background/90"
	>
		Drop the videos here
	</div>
{/if}

<script lang="ts">
	import type { Snippet } from 'svelte';
	import type { ZoneEditor } from './editor.svelte';
	import ZoneCanvas from './zone-canvas.svelte';

	interface Props {
		editor: ZoneEditor;
		/** Size of the picture, 0 until it is known */
		width: number;
		height: number;
		/** The picture or video. It fills its box. */
		children: Snippet;
	}

	let { editor, width, height, children }: Props = $props();

	const TOOLS = [
		{ value: 'polygon', label: 'Zone' },
		{ value: 'line', label: 'Line' }
	] as const;

	const hint = $derived.by(() => {
		if (editor.canFinish) return 'Click the first point to close the zone.';
		if (editor.draft.length > 0) return 'Click to set the next point.';
		if (editor.selectedId) return 'Drag the points to change the shape. Click outside when done.';
		if (editor.tool === 'line') return 'Click two points. Objects that cross the line are counted.';
		return 'Click the corners of the area to watch.';
	});

	function onkeydown(e: KeyboardEvent) {
		const target = e.target as HTMLElement;
		if (target.closest('input, select, textarea, dialog')) return;
		if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'z') editor.undo();
		else if (e.key === 'Escape') {
			editor.draft = [];
			editor.selectedId = null;
		} else if (e.key === 'Enter' && editor.canFinish && target === document.body) editor.finish();
		else if (e.key === 'Backspace' && editor.draft.length > 0) editor.undo();
		else if ((e.key === 'Delete' || e.key === 'Backspace') && editor.selectedId) {
			editor.remove(editor.selectedId);
		} else return;
		e.preventDefault();
	}
</script>

<svelte:window {onkeydown} />

<div class="grid content-start gap-2">
	<div class="row">
		<div class="flex gap-4" role="radiogroup" aria-label="Shape to draw">
			{#each TOOLS as { value, label } (value)}
				<label class="check">
					<input
						type="radio"
						name="tool"
						checked={editor.tool === value}
						onchange={() => editor.setTool(value)}
					/>
					{label}
				</label>
			{/each}
		</div>
		<div class="flex">
			{#if editor.canFinish}
				<button class="btn btn-quiet" onclick={editor.finish}>Close zone</button>
			{/if}
			<button class="btn btn-quiet" disabled={!editor.canUndo} onclick={editor.undo}>Undo</button>
			<button class="btn btn-quiet" onclick={editor.addDefaultShape}>
				{editor.tool === 'line' ? 'Add a line' : 'Add a rectangle'}
			</button>
		</div>
	</div>
	<!-- The box has exactly the shape of the picture, so positions in both are the same. -->
	<div
		class="screen relative mx-auto aspect-video w-full overflow-visible!"
		style:aspect-ratio={width ? `${width} / ${height}` : undefined}
		style:max-width={width ? `calc((100dvh - 12rem) * ${width / height})` : undefined}
	>
		{@render children()}
		{#if width}
			<ZoneCanvas
				bind:zones={editor.zones}
				bind:selectedId={editor.selectedId}
				bind:draft={editor.draft}
				tool={editor.tool}
				draftColor={editor.color}
				onfinish={editor.finish}
				onedit={editor.remember}
			/>
		{/if}
	</div>
	<p class="note" role="status">{hint}</p>
</div>

<script lang="ts">
	import type { Snippet } from 'svelte';
	import type { ZoneEditor } from './editor.svelte.ts';
	import ZoneCanvas from './zone-canvas.svelte';

	interface Props {
		editor: ZoneEditor;
		previewFailed: boolean;
		/** Size of the picture, 0 until it is known */
		width: number;
		height: number;
		/** The picture or video. It fills its box. */
		children: Snippet;
	}

	let { editor, width, height, previewFailed, children }: Props = $props();

	const TOOLS = [
		{ value: 'polygon', label: 'Zone' },
		{ value: 'line', label: 'Line' }
	] as const;

	const hint = $derived.by(() => {
		if (!width) return 'Draw when the picture appears.';
		if (editor.canFinish) return 'Select the first point or choose Close zone.';
		if (editor.draft.length > 0) return 'Place the next point.';
		if (editor.selectedId)
			return 'Drag the points to adjust the shape. Select an empty area to deselect it.';
		if (editor.tool === 'line') return 'Place two points to count objects crossing a line.';
		return 'Place points around the area you want to count in.';
	});

	function onkeydown(e: KeyboardEvent) {
		const target = e.target as Element;
		if (target.closest('input, select, textarea, dialog, [contenteditable]')) return;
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

<div class="grid content-start gap-2 px-4 py-2 md:px-5">
	<div class="row" hidden={previewFailed}>
		<div class="segments" role="radiogroup" aria-label="Shape to draw">
			{#each TOOLS as { value, label } (value)}
				<label>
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
		<div class="-mr-2 flex">
			<button class="btn btn-quiet" disabled={!editor.canUndo} onclick={editor.undo}>Undo</button>
			<button
				class="btn btn-quiet"
				disabled={!width || editor.draft.length > 0}
				onclick={editor.addDefaultShape}
			>
				{editor.tool === 'line' ? 'Add a line' : 'Add a rectangle'}
			</button>
		</div>
	</div>
	<!-- The box has exactly the shape of the picture, so positions in both are the same. -->
	<div
		class="screen relative mx-auto aspect-video w-full overflow-visible!"
		style:aspect-ratio={width ? `${width} / ${height}` : undefined}
		style:max-width={width ? `calc((max(15rem, 100dvh - 11rem)) * ${width / height})` : undefined}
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
	<div class="row min-h-9" hidden={previewFailed}>
		<p class="note" role="status">{hint}</p>
		{#if editor.canFinish}
			<button class="btn" onclick={editor.finish}>Close zone</button>
		{/if}
	</div>
</div>

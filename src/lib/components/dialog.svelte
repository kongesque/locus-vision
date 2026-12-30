<script lang="ts">
	import type { Snippet } from 'svelte';

	interface Props {
		open: boolean;
		title: string;
		children: Snippet;
	}

	let { open = $bindable(), title, children }: Props = $props();
	let dialog = $state<HTMLDialogElement>();

	$effect(() => {
		if (open) dialog?.showModal();
		else dialog?.close();
	});

	function closeOnBackdrop(e: PointerEvent) {
		if (!dialog || e.target !== dialog) return;
		const box = dialog.getBoundingClientRect();
		const inside =
			e.clientX >= box.left &&
			e.clientX <= box.right &&
			e.clientY >= box.top &&
			e.clientY <= box.bottom;
		if (!inside) open = false;
	}
</script>

<dialog
	bind:this={dialog}
	class="m-auto w-[calc(100%-2rem)] max-w-md rounded-md border bg-background p-4 text-foreground backdrop:bg-black/50"
	aria-label={title}
	onclose={() => (open = false)}
	onpointerdown={closeOnBackdrop}
>
	{#if open}
		<h2 class="section-title mb-3">{title}</h2>
		{@render children()}
	{/if}
</dialog>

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
	class="m-auto max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-md overflow-y-auto rounded-lg border bg-surface p-5 text-foreground"
	aria-label={title}
	onclose={() => (open = false)}
	onpointerdown={closeOnBackdrop}
>
	{#if open}
		<h2 class="mb-4 text-base font-medium">{title}</h2>
		{@render children()}
	{/if}
</dialog>

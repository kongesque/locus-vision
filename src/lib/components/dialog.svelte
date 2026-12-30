<script lang="ts">
	import type { Snippet } from 'svelte';

	interface Props {
		open: boolean;
		title: string;
		/** Fills its box itself, without the title and the space around it. */
		large?: boolean;
		children: Snippet;
	}

	let { open = $bindable(), title, large = false, children }: Props = $props();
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
	class={[
		'm-auto max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] rounded-lg border text-foreground',
		large
			? 'h-160 max-w-3xl overflow-hidden bg-background md:h-128'
			: 'max-w-md overflow-y-auto bg-surface p-5'
	]}
	aria-label={title}
	onclose={() => (open = false)}
	onpointerdown={closeOnBackdrop}
>
	{#if open}
		{#if !large}<h2 class="mb-4 text-base font-semibold">{title}</h2>{/if}
		{@render children()}
	{/if}
</dialog>

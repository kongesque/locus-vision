<script lang="ts">
	import type { Snippet } from 'svelte';

	/** `text` says what is missing, the children say what to do about it. */
	let { text, children }: { text: string; children?: Snippet } = $props();
</script>

<div class="m-auto grid gap-1 p-6 text-center text-muted-foreground">
	<p class="font-medium text-foreground">{text}</p>
	{@render children?.()}
</div>

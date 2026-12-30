<script lang="ts">
	import type { Snippet } from 'svelte';

	/** `text` says what is missing, the children say what to do about it. */
	let { text, children }: { text: string; children?: Snippet } = $props();
</script>

<div class="grid gap-1 rounded-lg border bg-surface px-4 py-5 text-muted-foreground">
	<p class="font-medium text-foreground">{text}</p>
	{@render children?.()}
</div>

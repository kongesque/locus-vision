<script lang="ts">
	import type { Snippet } from 'svelte';

	/** `text` says what is missing, the children say what to do about it. */
	let { text, children }: { text: string; children?: Snippet } = $props();
</script>

<div class="card grid justify-items-center gap-1 py-16 text-center text-muted-foreground">
	<p class="text-foreground">{text}</p>
	{@render children?.()}
</div>

<script lang="ts">
	import type { Action } from '#lib/action.svelte.ts';

	/** What happened after a form was sent. */
	let { action, done = 'Saved' }: { action: Action; done?: string } = $props();
</script>

{#if action.error}
	<p class="notice notice-danger" role="alert">{action.error}</p>
{:else if action.done}
	<p class="text-success" role="status">{done}</p>
{/if}

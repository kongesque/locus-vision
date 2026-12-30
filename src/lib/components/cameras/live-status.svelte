<script lang="ts">
	import { formatSince } from '#lib/format.ts';
	import type { Live } from '#lib/live.svelte.ts';
	import Status from '../status.svelte';

	let { live }: { live: Live } = $props();
</script>

{#if live.state === 'live'}
	<Status kind="success">Live</Status>
{:else if live.state === 'connecting'}
	<Status kind="warning">Connecting</Status>
{:else}
	<Status kind="danger">Offline{live.since ? ` since ${formatSince(live.since)}` : ''}</Status>
{/if}

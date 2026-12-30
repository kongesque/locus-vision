<script lang="ts">
	import type { Live } from '#lib/live.svelte.ts';
	import Status from '../status.svelte';

	let { live }: { live: Live } = $props();
</script>

{#if live.state === 'live'}
	<Status kind="success">
		<span>
			Live{#if live.fps}<span class="max-sm:hidden">{` · ${live.fps.toFixed(1)} fps`}</span>{/if}
		</span>
	</Status>
{:else if live.state === 'connecting'}
	<Status kind="warning">Connecting</Status>
{:else}
	<Status kind="danger">Offline</Status>
{/if}

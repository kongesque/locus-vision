<script lang="ts">
	import type { VideoTask } from '#lib/types.ts';
	import Status from '../status.svelte';

	let { task }: { task: VideoTask } = $props();
</script>

<!-- Nothing when it is done -->
{#if task.status === 'failed'}
	<Status kind="danger">Failed</Status>
{:else if task.status === 'processing'}
	<Status kind="warning">Processing, {task.progress}%</Status>
{:else if task.status === 'uploading'}
	<Status kind="warning">Uploading</Status>
{:else if task.status !== 'completed'}
	<Status kind="neutral">Queued</Status>
{/if}

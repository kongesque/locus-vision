<script lang="ts">
	import type { VideoTask } from '#lib/types.ts';
	import Status from '../status.svelte';

	let { task }: { task: VideoTask } = $props();
</script>

{#if task.status === 'completed'}
	<Status kind="success">Completed</Status>
{:else if task.status === 'failed'}
	<Status kind="danger">Failed</Status>
{:else if task.status === 'processing'}
	<Status kind="warning"><span class="tabular-nums">Processing, {task.progress}%</span></Status>
{:else if task.status === 'uploading'}
	<Status kind="warning">Uploading</Status>
{:else}
	<Status kind="neutral">Queued</Status>
{/if}

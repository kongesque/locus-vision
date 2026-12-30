<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { api } from '#lib/api.ts';
	import ConfirmDialog from '#lib/components/confirm-dialog.svelte';
	import Page from '#lib/components/page.svelte';
	import Progress from '#lib/components/progress.svelte';
	import RenameDialog from '#lib/components/rename-dialog.svelte';
	import VideoResult from '#lib/components/videos/video-result.svelte';
	import VideoStatus from '#lib/components/videos/video-status.svelte';
	import ZoneCounts from '#lib/components/zone-counts.svelte';
	import { formatDate, parseUtc } from '#lib/format.ts';
	import { canEdit } from '#lib/permissions.ts';
	import { Polled } from '#lib/polled.svelte.ts';
	import type { VideoTask } from '#lib/types.ts';

	let { data } = $props();

	const path = `/api/videos/${page.params.taskId}`;
	const polled = new Polled(
		() => api<VideoTask>(path),
		2000,
		({ status }) => status === 'completed' || status === 'failed'
	);
	let renaming = $state(false);
	let deleting = $state(false);

	const task = $derived(polled.data);
	const name = $derived(task ? task.name || task.filename : 'Video');
	const facts = $derived(
		[
			['Length', task?.duration],
			['Model', task?.model_name],
			['Frames per second', task?.fps],
			['Added', task && formatDate(parseUtc(task.created_at))]
		].filter(([, value]) => value)
	);

	async function rename(newName: string) {
		polled.data = await api<VideoTask>(path, { method: 'PUT', json: { name: newName } });
	}

	async function remove() {
		await api(path, { method: 'DELETE' });
		await goto('/video-analytics');
	}
</script>

{#snippet factsList()}
	<dl class="grid gap-2 border-t pt-3">
		{#each facts as [label, value] (label)}
			<div class="flex justify-between gap-4">
				<dt class="text-muted-foreground">{label}</dt>
				<dd class="min-w-0 text-right wrap-anywhere">{value}</dd>
			</div>
		{/each}
	</dl>
{/snippet}

<Page title={name} back={{ href: '/video-analytics', label: 'Videos' }}>
	{#snippet status()}
		{#if task}<VideoStatus {task} />{/if}
	{/snippet}
	{#snippet actions()}
		{#if task && canEdit(data.user)}
			<button class="btn btn-quiet" onclick={() => (renaming = true)}>Rename</button>
			<button class="btn btn-quiet" onclick={() => (deleting = true)}>Delete</button>
		{/if}
	{/snippet}

	{#if polled.error}<p class="notice notice-danger" role="alert">{polled.error}</p>{/if}

	{#if task}
		{#if task.status === 'completed'}
			<VideoResult {task}>
				{#snippet summary()}
					<ZoneCounts total={task.total_count ?? 0} zones={task.zones} counts={task.zone_counts} />
					<div class="flex flex-wrap gap-2">
						<a class="btn" href="{path}/result" download="{name}.mp4">Download video</a>
						<a class="btn" href="{path}/data" download="{name}.json">Download data</a>
					</div>
					{@render factsList()}
				{/snippet}
			</VideoResult>
		{:else}
			<div class="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_19rem] xl:gap-6">
				{#if task.status === 'failed'}
					<div class="notice notice-danger self-start" role="alert">
						<p class="font-medium">The video could not be processed.</p>
						{#if task.error_message}<p class="wrap-anywhere">{task.error_message}</p>{/if}
					</div>
				{:else}
					<div class="notice self-start bg-surface">
						{#if task.status === 'processing'}
							<Progress label="Processing" value={task.progress} />
						{/if}
						<p class="text-muted-foreground">
							{task.status === 'uploading'
								? 'Processing starts after the upload finishes.'
								: 'You can leave this page while the video is in the queue.'}
						</p>
					</div>
				{/if}
				{@render factsList()}
			</div>
		{/if}
	{:else if !polled.error}
		<p class="text-muted-foreground">Loading</p>
	{/if}
</Page>

<RenameDialog bind:open={renaming} {name} onrename={rename} />
<ConfirmDialog
	bind:open={deleting}
	title="Delete video"
	text={`“${name}” and its results will be deleted. This cannot be undone.`}
	button="Delete video"
	onconfirm={remove}
/>

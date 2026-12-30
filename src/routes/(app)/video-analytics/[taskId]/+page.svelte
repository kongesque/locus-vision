<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { api } from '$lib/api';
	import ConfirmDialog from '$lib/components/confirm-dialog.svelte';
	import Page from '$lib/components/page.svelte';
	import Progress from '$lib/components/progress.svelte';
	import RenameDialog from '$lib/components/rename-dialog.svelte';
	import VideoResult from '$lib/components/videos/video-result.svelte';
	import VideoStatus from '$lib/components/videos/video-status.svelte';
	import ZoneCounts from '$lib/components/zone-counts.svelte';
	import { formatDate, parseUtc } from '$lib/format';
	import { canEdit } from '$lib/permissions';
	import { Polled } from '$lib/polled.svelte';
	import type { VideoTask } from '$lib/types';
	import { parseZones } from '$lib/zones';

	let { data } = $props();

	const path = `/api/video/${page.params.taskId}`;
	const polled = new Polled(
		() => api<VideoTask>(`${path}/status`),
		2000,
		({ status }) => status === 'completed' || status === 'failed'
	);
	let renaming = $state(false);
	let deleting = $state(false);

	const task = $derived(polled.data);
	const name = $derived(task ? task.name || task.filename : 'Video');
	const zones = $derived(parseZones(task?.zones));
	const counts = $derived<Record<string, number>>(JSON.parse(task?.zone_counts || '{}'));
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

<Page title={name} back={{ href: '/video-analytics', label: 'Videos' }}>
	{#snippet status()}
		{#if task}<VideoStatus {task} />{/if}
	{/snippet}
	{#snippet actions()}
		{#if task?.status === 'completed'}
			<a class="btn" href="{path}/result" download="{name}.mp4">Download video</a>
			<a class="btn" href="{path}/data" download="{name}.json">Download data</a>
		{/if}
		{#if task && canEdit(data.user)}
			<button class="btn" onclick={() => (renaming = true)}>Rename</button>
			<button class="btn" onclick={() => (deleting = true)}>Delete</button>
		{/if}
	{/snippet}

	{#if polled.error}<p class="notice notice-danger" role="alert">{polled.error}</p>{/if}

	{#if task}
		<div class="grid gap-4 lg:grid-cols-[minmax(0,1fr)_20rem]">
			<div class="grid content-start gap-4">
				{#if task.status === 'completed'}
					<VideoResult {task} />
				{:else if task.status === 'failed'}
					<div class="notice notice-danger" role="alert">
						<p class="font-medium">The video could not be processed.</p>
						{#if task.error_message}<p class="wrap-anywhere">{task.error_message}</p>{/if}
					</div>
				{:else}
					<div class="card">
						{#if task.status === 'processing'}
							<p class="tabular-nums">Processing, {task.progress}%</p>
							<Progress class="mt-2" label="Processing" value={task.progress} />
						{:else}
							<p>Waiting for the videos before this one.</p>
						{/if}
						<p class="note mt-2">
							You can leave this page. The result appears here when it is ready.
						</p>
					</div>
				{/if}
			</div>
			<div class="grid content-start gap-4">
				{#if task.status === 'completed'}
					<ZoneCounts total={task.total_count ?? 0} {zones} {counts} />
				{/if}
				<dl class="grid gap-2 rounded-md border p-3">
					{#each facts as [label, value] (label)}
						<div class="flex justify-between gap-4">
							<dt class="text-muted-foreground">{label}</dt>
							<dd class="text-right tabular-nums">{value}</dd>
						</div>
					{/each}
				</dl>
			</div>
		</div>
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

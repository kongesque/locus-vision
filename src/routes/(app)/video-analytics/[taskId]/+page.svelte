<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { api } from '#lib/api.ts';
	import LiveBoxes from '#lib/components/cameras/live-boxes.svelte';
	import ConfirmDialog from '#lib/components/confirm-dialog.svelte';
	import MoreMenu from '#lib/components/more-menu.svelte';
	import Page from '#lib/components/page.svelte';
	import Progress from '#lib/components/progress.svelte';
	import RenameDialog from '#lib/components/rename-dialog.svelte';
	import VideoStatus from '#lib/components/videos/video-status.svelte';
	import ZoneCounts from '#lib/components/zone-counts.svelte';
	import { formatDate, parseUtc } from '#lib/format.ts';
	import { canEdit } from '#lib/permissions.ts';
	import { Polled } from '#lib/polled.svelte.ts';
	import type { VideoTask } from '#lib/types.ts';

	let { data } = $props();

	const path = `/api/videos/${page.params.taskId}`;
	const back = { href: '/video-analytics', label: 'Videos' };
	const polled = new Polled(
		() => api<VideoTask>(path),
		2000,
		({ status }) => status === 'completed' || status === 'failed'
	);
	let width = $state(0);
	let height = $state(0);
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

{#snippet side()}
	<div class="bar"><h2 class="font-semibold">Results</h2></div>
	<div class="@container grid flex-1 content-start gap-8 overflow-y-auto px-4 py-5 md:px-5">
		{#if task?.status === 'completed'}
			<ZoneCounts total={task.total_count ?? 0} zones={task.zones} counts={task.zone_counts} />
		{/if}
		<dl class="grid gap-2">
			{#each facts as [label, value] (label)}
				<div class="flex justify-between gap-4">
					<dt class="text-muted-foreground">{label}</dt>
					<dd class="min-w-0 text-right wrap-anywhere">{value}</dd>
				</div>
			{/each}
		</dl>
	</div>
	{#if task?.status === 'completed'}
		<div class="flex items-center border-t py-1 pr-2 pl-4 md:pr-3 md:pl-5">
			<span class="note flex-1">Boxes and counts of each picture</span>
			<a class="btn btn-quiet" href="{path}/data" download="{name}.json">Download</a>
		</div>
	{/if}
{/snippet}

<Page title={name} {back} full side={task && side} error={polled.error} loading={!task}>
	{#snippet status()}
		{#if task}<VideoStatus {task} />{/if}
	{/snippet}
	{#snippet actions()}
		{#if task && canEdit(data.user)}
			<MoreMenu>
				<button onclick={() => (renaming = true)}>Rename</button>
				<button class="text-danger" onclick={() => (deleting = true)}>Delete</button>
			</MoreMenu>
		{/if}
	{/snippet}

	{#if task}
		{#if task.status === 'completed'}
			<div class="relative aspect-video min-h-0 bg-black">
				<img
					bind:naturalWidth={width}
					bind:naturalHeight={height}
					class="absolute inset-0 size-full object-contain"
					src="{path}/thumbnail"
					alt="The middle of the video"
				/>
				{#if width}<LiveBoxes boxes={[]} zones={task.zones} {width} {height} />{/if}
			</div>
		{:else if task.status === 'failed'}
			<div class="notice notice-danger m-auto max-w-md" role="alert">
				<p class="font-medium">The video could not be processed.</p>
				{#if task.error_message}<p class="wrap-anywhere">{task.error_message}</p>{/if}
			</div>
		{:else}
			<div class="m-auto grid w-full max-w-sm gap-3 p-6">
				{#if task.status === 'processing'}
					<Progress label="Processing" value={task.progress} />
				{/if}
				<p class="text-center text-muted-foreground">
					{task.status === 'uploading'
						? 'Processing starts after the upload finishes.'
						: task.status === 'processing'
							? 'You can leave this page while the video is processed.'
							: 'You can leave this page while the video is in the queue.'}
				</p>
			</div>
		{/if}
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

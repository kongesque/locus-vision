<script lang="ts">
	import { api } from '#lib/api.ts';
	import ConfirmDialog from '#lib/components/confirm-dialog.svelte';
	import Empty from '#lib/components/empty.svelte';
	import Page from '#lib/components/page.svelte';
	import UploadButton from '#lib/components/videos/upload-button.svelte';
	import VideoTable from '#lib/components/videos/video-table.svelte';
	import { canEdit } from '#lib/permissions.ts';
	import { Polled } from '#lib/polled.svelte.ts';
	import type { VideoTask } from '#lib/types.ts';

	let { data } = $props();

	const history = new Polled(() => api<VideoTask[]>('/api/videos'), 5000);
	let search = $state('');
	let uploadError = $state('');
	let deleting = $state(false);
	let selected = $state.raw<VideoTask>();

	const editable = $derived(canEdit(data.user));
	const tasks = $derived(history.data ?? []);
	const found = $derived(
		tasks.filter((task) =>
			(task.name || task.filename).toLowerCase().includes(search.trim().toLowerCase())
		)
	);
	const error = $derived(uploadError || history.error);

	async function remove() {
		await api(`/api/videos/${selected!.id}`, { method: 'DELETE' });
		await history.refresh();
	}
</script>

<Page title="Videos">
	{#snippet actions()}
		{#if tasks.length > 0}
			<input
				class="input input-quiet w-28 px-2! md:w-48"
				type="search"
				placeholder="Search"
				aria-label="Search videos"
				bind:value={search}
			/>
		{/if}
		{#if editable}<UploadButton onerror={(message) => (uploadError = message)} />{/if}
	{/snippet}

	{#if error}<p class="notice notice-danger" role="alert">{error}</p>{/if}

	{#if tasks.length > 0}
		{#if found.length > 0}
			<VideoTable
				tasks={found}
				ondelete={editable
					? (task) => {
							selected = task;
							deleting = true;
						}
					: undefined}
			/>
		{:else}
			<Empty text="No video with this name" />
		{/if}
	{:else if history.data}
		<Empty text="No videos yet">
			{#if editable}<p>Upload videos, or drop them on this page.</p>{/if}
		</Empty>
	{:else if !error}
		<p class="m-auto text-muted-foreground">Loading</p>
	{/if}
</Page>

<ConfirmDialog
	bind:open={deleting}
	title="Delete video"
	text={`“${selected?.name || selected?.filename}” and its results will be deleted. This cannot be undone.`}
	button="Delete video"
	onconfirm={remove}
/>

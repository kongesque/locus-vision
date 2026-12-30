<script lang="ts">
	import { page } from '$app/state';
	import { api } from '#lib/api.ts';
	import AddCamera from '#lib/components/cameras/add-camera.svelte';
	import CameraCard from '#lib/components/cameras/camera-card.svelte';
	import Empty from '#lib/components/empty.svelte';
	import ModelMissing from '#lib/components/model-missing.svelte';
	import Page from '#lib/components/page.svelte';
	import { canEdit } from '#lib/permissions.ts';
	import { Polled } from '#lib/polled.svelte.ts';
	import type { Camera, SystemStats } from '#lib/types.ts';

	let { data } = $props();

	const DISK_WARNING_PERCENT = 90;
	const COLUMNS_KEY = 'camera-columns';
	const COLUMNS = [1, 2, 3, 4, 5, 6];
	const savedColumns = Number(localStorage.getItem(COLUMNS_KEY));

	let columns = $state(COLUMNS.includes(savedColumns) ? savedColumns : 3);
	let grid = $state<HTMLElement>();
	let adding = $state(page.url.searchParams.has('add'));

	const editable = $derived(canEdit(data.user));
	const polled = new Polled(() => api<Camera[]>('/api/cameras'), 5000);
	const system = new Polled(() => api<SystemStats>('/api/system/stats'), 60_000);
	const disk = $derived(system.data?.storage.total);
	const cameras = $derived(polled.data?.filter((c) => c.status !== 'draft') ?? []);
	const drafts = $derived(polled.data?.filter((c) => c.status === 'draft') ?? []);
</script>

<Page title="Cameras">
	{#snippet actions()}
		{#if cameras.length > 0 || (!polled.data && !polled.error)}
			<label class="hidden items-center gap-2 text-muted-foreground lg:flex">
				Columns
				<select
					class="input w-auto"
					bind:value={columns}
					disabled={cameras.length === 0}
					onchange={() => localStorage.setItem(COLUMNS_KEY, String(columns))}
				>
					{#each COLUMNS as count (count)}
						<option value={count}>{count}</option>
					{/each}
				</select>
			</label>
			{#if document.fullscreenEnabled}
				<button
					class="btn"
					disabled={cameras.length === 0}
					onclick={() => grid?.requestFullscreen()}
				>
					Full screen
				</button>
			{/if}
		{/if}
		{#if editable}
			<button class="btn btn-primary" onclick={() => (adding = true)}>Add camera</button>
		{/if}
	{/snippet}

	{#if polled.error}<p class="notice notice-danger" role="alert">{polled.error}</p>{/if}
	{#if disk && disk.percent >= DISK_WARNING_PERCENT}
		<p class="notice notice-danger" role="alert">
			The disk is almost full, {disk.free_gb} GB are free.
		</p>
	{/if}
	{#if editable}<ModelMissing />{/if}

	{#if cameras.length > 0}
		<div
			bind:this={grid}
			class={[
				'fullscreen:overflow-y-auto fullscreen:p-4 grid auto-rows-min grid-cols-1 gap-5 bg-background md:grid-cols-[repeat(min(2,var(--columns)),minmax(0,1fr))] lg:grid-cols-[repeat(var(--columns),minmax(0,1fr))]',
				cameras.length === 1 && 'fullscreen:max-w-none max-w-4xl'
			]}
			style:--columns={Math.min(columns, cameras.length)}
		>
			{#each cameras as camera (camera.id)}<CameraCard {camera} />{/each}
		</div>
	{:else if polled.data}
		<Empty text="No cameras yet">
			{#if editable}<p>Add an RTSP or HTTP camera, or one that is connected by USB.</p>{/if}
		</Empty>
	{:else if !polled.error}
		<p class="text-muted-foreground">Loading</p>
	{/if}

	{#if editable && drafts.length > 0}
		<section>
			<h2 class="section-title mb-2">Not set up yet</h2>
			<ul class="list">
				{#each drafts as camera (camera.id)}
					<li class="row px-4 py-2.5">
						<span class="min-w-0 wrap-anywhere">{camera.name}</span>
						<a class="link" href="/create/{camera.id}">Finish setup</a>
					</li>
				{/each}
			</ul>
		</section>
	{/if}
</Page>

{#if editable}<AddCamera bind:open={adding} />{/if}

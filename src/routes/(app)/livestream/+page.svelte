<script lang="ts">
	import { page } from '$app/state';
	import { api } from '#lib/api.ts';
	import { loadCameras } from '#lib/cameras.svelte.ts';
	import AddCamera from '#lib/components/cameras/add-camera.svelte';
	import CameraCard from '#lib/components/cameras/camera-card.svelte';
	import Icon from '#lib/components/icon.svelte';
	import ModelMissing from '#lib/components/model-missing.svelte';
	import Page from '#lib/components/page.svelte';
	import { canEdit } from '#lib/permissions.ts';
	import { Polled } from '#lib/polled.svelte.ts';
	import type { SystemStats } from '#lib/types.ts';

	let { data } = $props();

	const DISK_WARNING_PERCENT = 90;
	const COLUMNS_KEY = 'camera-columns';

	/** 0: chosen by the number of cameras, so that the pictures are large. Two are best one above the other. */
	let columns = $state(Number(localStorage.getItem(COLUMNS_KEY)) || 0);
	let grid = $state<HTMLElement>();
	let adding = $state(page.url.searchParams.has('add'));

	const editable = $derived(canEdit(data.user));
	const polled = new Polled(loadCameras, 5000);
	const system = new Polled(() => api<SystemStats>('/api/system/stats'), 60_000);
	const disk = $derived(system.data?.storage.total);
	const cameras = $derived(polled.data?.filter((c) => c.status !== 'draft') ?? []);
	const drafts = $derived(polled.data?.filter((c) => c.status === 'draft') ?? []);
	const shownColumns = $derived(
		Math.min(
			columns || (cameras.length > 2 ? Math.ceil(Math.sqrt(cameras.length)) : 1),
			cameras.length
		)
	);
</script>

<Page title="Cameras" full>
	{#snippet actions()}
		{#if cameras.length > 1}
			<select
				class="input input-quiet max-lg:hidden"
				aria-label="Columns"
				title="Columns"
				bind:value={columns}
				onchange={() => localStorage.setItem(COLUMNS_KEY, String(columns))}
			>
				<option value={0}>Auto columns</option>
				{#each [1, 2, 3, 4, 5, 6] as count (count)}
					<option value={count}>{count} {count === 1 ? 'column' : 'columns'}</option>
				{/each}
			</select>
		{/if}
		{#if cameras.length > 0 && document.fullscreenEnabled}
			<button
				class="btn btn-quiet btn-icon"
				aria-label="Full screen"
				title="Full screen"
				onclick={() => grid?.requestFullscreen()}
			>
				<Icon name="maximize" />
			</button>
		{/if}
		{#if editable}
			<button class="btn btn-quiet" onclick={() => (adding = true)}>
				<Icon name="plus" />Add camera
			</button>
		{/if}
	{/snippet}

	<div class="contents *:m-4">
		{#if polled.error}<p class="notice notice-danger" role="alert">{polled.error}</p>{/if}
		{#if disk && disk.percent >= DISK_WARNING_PERCENT}
			<p class="notice notice-danger" role="alert">
				The disk is almost full, {disk.free_gb} GB are free.
			</p>
		{/if}
		{#if editable}<ModelMissing />{/if}
	</div>

	{#if cameras.length > 0}
		<!-- The gap is the line between the cameras. -->
		<div
			bind:this={grid}
			class="grid grid-cols-1 content-start gap-px bg-border md:grid-cols-2 lg:flex-1 lg:auto-rows-[minmax(13rem,1fr)] lg:grid-cols-[repeat(var(--columns),minmax(0,1fr))] lg:content-stretch"
			style:--columns={shownColumns}
			style:--last={shownColumns - ((cameras.length - 1) % shownColumns)}
		>
			{#each cameras as camera (camera.id)}<CameraCard
					{camera}
					alone={cameras.length === 1}
				/>{/each}
		</div>
	{:else if polled.data && drafts.length === 0}
		<div class="m-auto grid justify-items-center gap-4 p-6 text-center">
			<p class="text-muted-foreground">
				{editable ? 'Add a network or USB camera to start counting.' : 'No cameras yet'}
			</p>
			{#if editable}
				<button class="btn btn-primary" onclick={() => (adding = true)}>Add camera</button>
			{/if}
		</div>
	{:else if !polled.data && !polled.error}
		<p class="m-auto text-muted-foreground">Loading</p>
	{/if}

	{#if editable && drafts.length > 0}
		<section class="border-t p-4 md:px-5">
			<h2 class="note mb-1">Not set up yet</h2>
			<ul>
				{#each drafts as camera (camera.id)}
					<li class="row py-1.5">
						<span class="min-w-0 wrap-anywhere">{camera.name}</span>
						<a class="link" href="/create/{camera.id}">Finish setup</a>
					</li>
				{/each}
			</ul>
		</section>
	{/if}
</Page>

{#if editable}<AddCamera bind:open={adding} />{/if}

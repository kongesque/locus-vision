<script lang="ts">
	import { page } from '$app/state';
	import { api } from '$lib/api';
	import AddCamera from '$lib/components/cameras/add-camera.svelte';
	import CameraCard from '$lib/components/cameras/camera-card.svelte';
	import Empty from '$lib/components/empty.svelte';
	import Page from '$lib/components/page.svelte';
	import { canEdit } from '$lib/permissions';
	import { Polled } from '$lib/polled.svelte';
	import type { Camera, SystemStats } from '$lib/types';
	import { onMount, untrack } from 'svelte';

	let { data } = $props();

	/** Browsers open 6 connections to a server. Two stay free for everything else. */
	const MAX_LIVE = 4;
	const YEAR = 60 * 60 * 24 * 365;

	let columns = $state(untrack(() => data.columns));
	let grid = $state<HTMLElement>();
	let canFullscreen = $state(false);
	let adding = $state(untrack(() => page.url.searchParams.has('add')));

	const editable = $derived(canEdit(data.user));
	const polled = new Polled(async () => {
		const [cameras, stats] = await Promise.all([
			api<Camera[]>('/api/cameras'),
			api<SystemStats>('/api/system/stats')
		]);
		return { cameras, running: new Map(stats.cameras.map((c) => [c.id, c.fps])) };
	}, 5000);
	const cameras = $derived(polled.data?.cameras.filter((c) => c.status !== 'draft') ?? []);
	const drafts = $derived(polled.data?.cameras.filter((c) => c.status === 'draft') ?? []);

	onMount(() => {
		canFullscreen = document.fullscreenEnabled;
	});

	function saveColumns() {
		document.cookie = `livestream_cols=${columns}; path=/; max-age=${YEAR}; samesite=lax`;
	}
</script>

<Page title="Cameras">
	{#snippet actions()}
		{#if cameras.length > 0}
			<label class="hidden items-center gap-2 text-muted-foreground md:flex">
				Columns
				<select class="input w-auto" bind:value={columns} onchange={saveColumns}>
					{#each [1, 2, 3, 4, 5, 6] as count (count)}
						<option value={count}>{count}</option>
					{/each}
				</select>
			</label>
			{#if canFullscreen}
				<button class="btn" onclick={() => grid?.requestFullscreen()}>Full screen</button>
			{/if}
		{/if}
		{#if editable}
			<button class="btn btn-primary" onclick={() => (adding = true)}>Add camera</button>
		{/if}
	{/snippet}

	{#if polled.error}<p class="notice notice-danger" role="alert">{polled.error}</p>{/if}

	{#if cameras.length > 0}
		<div
			bind:this={grid}
			class="grid auto-rows-min gap-4 bg-background md:grid-cols-[repeat(var(--columns),minmax(0,1fr))] [&:fullscreen]:overflow-y-auto [&:fullscreen]:p-4"
			style:--columns={columns}
		>
			{#each cameras as camera, i (camera.id)}
				<CameraCard {camera} fps={polled.data?.running.get(camera.id)} live={i < MAX_LIVE} />
			{/each}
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
			<ul class="divide-y rounded-md border">
				{#each drafts as camera (camera.id)}
					<li class="row px-3 py-2">
						{camera.name}
						<a class="link" href="/create/{camera.id}">Finish setup</a>
					</li>
				{/each}
			</ul>
		</section>
	{/if}
</Page>

{#if editable}<AddCamera bind:open={adding} />{/if}

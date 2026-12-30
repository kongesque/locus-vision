<script lang="ts">
	import { api } from '$lib/api';
	import Empty from '$lib/components/empty.svelte';
	import ModelMissing from '$lib/components/model-missing.svelte';
	import Page from '$lib/components/page.svelte';
	import Status from '$lib/components/status.svelte';
	import VideoTable from '$lib/components/videos/video-table.svelte';
	import { canEdit } from '$lib/permissions';
	import { Polled } from '$lib/polled.svelte';
	import type { Camera, SystemStats, VideoTask } from '$lib/types';

	let { data } = $props();

	const RECENT_VIDEOS = 5;
	const DISK_WARNING_PERCENT = 90;

	const polled = new Polled(async () => {
		const [cameras, videos, stats] = await Promise.all([
			api<Camera[]>('/api/cameras'),
			api<VideoTask[]>('/api/video/history'),
			api<SystemStats>('/api/system/stats')
		]);
		return {
			cameras: cameras.filter((c) => c.status !== 'draft'),
			videos,
			fps: new Map(stats.cameras.map((c) => [c.id, c.fps])),
			disk: stats.storage.total
		};
	}, 5000);
	const editable = $derived(canEdit(data.user));
</script>

<Page title="Overview">
	{#if polled.error}<p class="notice notice-danger" role="alert">{polled.error}</p>{/if}
	{#if editable}<ModelMissing />{/if}

	{#if polled.data}
		{@const { cameras, videos, fps, disk } = polled.data}
		{@const waiting = videos.filter(
			(v) => v.status === 'pending' || v.status === 'processing'
		).length}
		{#if disk.percent >= DISK_WARNING_PERCENT}
			<p class="notice notice-danger" role="alert">
				The disk is almost full, {disk.free_gb} GB are free.
			</p>
		{/if}

		<section>
			<div class="row mb-2">
				<h2 class="section-title">Cameras</h2>
				{#if editable}<a class="link" href="/livestream?add">Add camera</a>{/if}
			</div>
			{#if cameras.length > 0}
				<ul class="divide-y rounded-md border">
					{#each cameras as camera (camera.id)}
						{@const speed = fps.get(camera.id)}
						<li class="row px-3 py-2.5">
							<a class="font-medium wrap-anywhere hover:underline" href="/livestream/{camera.id}">
								{camera.name}
							</a>
							{#if speed}
								<Status kind="success">Running, {speed.toFixed(1)} fps</Status>
							{:else if speed === 0}
								<Status kind="warning">Connecting</Status>
							{:else}
								<Status kind="neutral">Starts when you open it</Status>
							{/if}
						</li>
					{/each}
				</ul>
			{:else}
				<Empty text="No cameras yet" />
			{/if}
		</section>

		<section>
			<div class="row mb-2">
				<h2 class="section-title">Recent videos</h2>
				<a class="link" href="/video-analytics">
					{waiting > 0 ? `All videos, ${waiting} in the queue` : 'All videos'}
				</a>
			</div>
			{#if videos.length > 0}
				<VideoTable tasks={videos.slice(0, RECENT_VIDEOS)} />
			{:else}
				<Empty text="No videos yet" />
			{/if}
		</section>
	{:else if !polled.error}
		<p class="text-muted-foreground">Loading</p>
	{/if}
</Page>

<script lang="ts">
	import { api } from '#lib/api.ts';
	import Empty from '#lib/components/empty.svelte';
	import ModelMissing from '#lib/components/model-missing.svelte';
	import Page from '#lib/components/page.svelte';
	import Status from '#lib/components/status.svelte';
	import VideoTable from '#lib/components/videos/video-table.svelte';
	import { canEdit } from '#lib/permissions.ts';
	import { Polled } from '#lib/polled.svelte.ts';
	import type { Camera, SystemStats, VideoTask } from '#lib/types.ts';

	let { data } = $props();

	const RECENT_VIDEOS = 5;
	const DISK_WARNING_PERCENT = 90;

	const polled = new Polled(async () => {
		const [cameras, videos, stats] = await Promise.all([
			api<Camera[]>('/api/cameras'),
			api<VideoTask[]>('/api/videos'),
			api<SystemStats>('/api/system/stats')
		]);
		return {
			cameras: cameras.filter((c) => c.status !== 'draft'),
			drafts: cameras.filter((c) => c.status === 'draft'),
			videos,
			fps: new Map(stats.cameras.map((c) => [c.id, c.fps])),
			disk: stats.storage.total
		};
	}, 5000);
	const editable = $derived(canEdit(data.user));
</script>

<Page title="Overview">
	{#snippet actions()}
		{#if editable && polled.data}
			{#if polled.data.cameras.length === 0 && polled.data.drafts.length === 1}
				<a class="btn btn-primary" href="/create/{polled.data.drafts[0].id}">Finish camera setup</a>
			{:else}
				<a class="btn btn-primary" href="/livestream?add">Add camera</a>
			{/if}
		{/if}
	{/snippet}
	{#if polled.error}<p class="notice notice-danger" role="alert">{polled.error}</p>{/if}
	{#if editable}<ModelMissing />{/if}

	{#if polled.data}
		{const { cameras, drafts, videos, fps, disk } = $derived(polled.data)}
		{const waiting = $derived(
			videos.filter((v) => v.status !== 'completed' && v.status !== 'failed').length
		)}
		{#if disk.percent >= DISK_WARNING_PERCENT}
			<p class="notice notice-danger" role="alert">
				The disk is almost full, {disk.free_gb} GB are free.
			</p>
		{/if}

		<section class="w-full max-w-5xl">
			<div class="row mb-2">
				<h2 class="section-title">Cameras</h2>
				{#if cameras.length || (editable && drafts.length)}<a
						class="btn btn-quiet -mr-2"
						href="/livestream"
					>
						All cameras
					</a>{/if}
			</div>
			{#if cameras.length > 0}
				<ul class="list">
					{#each cameras as camera (camera.id)}
						{const speed = $derived(fps.get(camera.id))}
						<li class="row px-4 py-2.5">
							<a class="wrap-anywhere hover:underline" href="/livestream/{camera.id}">
								{camera.name}
							</a>
							{#if speed}
								<Status kind="success">Live · {speed.toFixed(1)} fps</Status>
							{:else if speed === 0}
								<Status kind="warning">Connecting</Status>
							{:else}
								<Status kind="neutral">Starting</Status>
							{/if}
						</li>
					{/each}
				</ul>
			{:else}
				{#if editable && drafts.length}
					<Empty
						text={drafts.length === 1
							? 'Camera setup is incomplete'
							: 'Cameras are waiting for setup'}
					/>
				{:else}
					<Empty text="No cameras yet" />
				{/if}
			{/if}
		</section>

		<section class="w-full max-w-5xl">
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

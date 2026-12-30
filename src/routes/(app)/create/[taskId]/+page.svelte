<script lang="ts">
	import { beforeNavigate, goto } from '$app/navigation';
	import { page } from '$app/state';
	import { Action } from '$lib/action.svelte';
	import { api, ApiError, upload } from '$lib/api';
	import LivePicture from '$lib/components/cameras/live-picture.svelte';
	import ClassPicker from '$lib/components/editor/class-picker.svelte';
	import DetectionSettings from '$lib/components/editor/detection-settings.svelte';
	import DrawingArea from '$lib/components/editor/drawing-area.svelte';
	import { ZoneEditor } from '$lib/components/editor/editor.svelte';
	import VideoPreview from '$lib/components/editor/video-preview.svelte';
	import ZoneList from '$lib/components/editor/zone-list.svelte';
	import Page from '$lib/components/page.svelte';
	import Progress from '$lib/components/progress.svelte';
	import { plural } from '$lib/format';
	import { Models } from '$lib/models.svelte';
	import { pending, type PendingVideo } from '$lib/pending-videos.svelte';
	import type { Camera } from '$lib/types';
	import { parseList, parseZones } from '$lib/zones';
	import { onMount } from 'svelte';

	const VIDEO_FPS = 12;

	const id = page.params.taskId!;
	const isVideo = pending.videos.some((video) => video.id === id);
	const models = new Models();
	const editor = new ZoneEditor();
	const save = new Action();

	let camera = $state.raw<Camera>();
	let loadError = $state('');
	let width = $state(0);
	let height = $state(0);
	let model = $state('');
	let fps = $state(VIDEO_FPS);
	let confidence = $state(0.25);
	/** Objects to count when there are no zones */
	let pictureClasses = $state.raw<string[]>([]);
	let classes = $state.raw<string[]>([]);
	/** Name and progress of the file that is being sent */
	let sending = $state<{ name: string; percent: number }>();

	const videos = $derived(pending.videos);
	const isInstalled = $derived(models.list.some((m) => m.name === model && m.installed));
	const title = $derived(camera ? `Set up ${camera.name}` : 'Process videos');
	const back = isVideo
		? { href: '/video-analytics', label: 'Videos' }
		: { href: '/livestream', label: 'Cameras' };

	onMount(async () => {
		if (isVideo) return;
		try {
			camera = await api<Camera>(`/api/cameras/${id}`);
			editor.zones = parseZones(camera.zones);
			pictureClasses = parseList<string>(camera.classes);
			model = camera.model_name;
			fps = camera.fps;
			confidence = camera.confidence_threshold;
		} catch (error) {
			const isMissing = error instanceof ApiError && error.status === 404;
			loadError = isMissing
				? 'There is nothing to set up here. Add a camera, or choose the videos again.'
				: (error as Error).message;
		}
	});

	$effect(() => {
		if (isVideo && !model) model = models.defaultName;
	});

	$effect(() => {
		classes = [];
		if (!isInstalled) return;
		const name = model;
		api<string[]>(`/api/models/${name}/classes`)
			.then((names) => {
				if (name === model) classes = names;
			})
			.catch(() => {});
	});

	const uploads = new AbortController();

	beforeNavigate(({ willUnload, cancel }) => {
		if (!sending) return;
		if (willUnload || !confirm('The upload has not finished. Stop it?')) cancel();
		else uploads.abort();
	});

	function settings() {
		return {
			zones: JSON.stringify(editor.zones),
			// Zones have their own classes.
			classes: JSON.stringify(editor.zones.length > 0 ? [] : pictureClasses),
			model_name: model,
			fps,
			confidence_threshold: confidence
		};
	}

	async function saveCamera() {
		const json = { ...settings(), status: 'active' };
		await api(`/api/cameras/${id}`, { method: 'PUT', json });
		await goto(`/livestream/${id}`);
	}

	async function sendVideo({ id: videoId, file }: PendingVideo) {
		const form = new FormData();
		for (const [key, value] of Object.entries(settings())) form.append(key, String(value));
		form.append('video', file);
		sending = { name: file.name, percent: 0 };
		try {
			const onprogress = (percent: number) => (sending = { name: file.name, percent });
			await upload(`/api/video/${videoId}/process`, form, onprogress, uploads.signal);
		} catch (error) {
			// It arrived before, only the answer got lost.
			if (!(error instanceof ApiError && error.status === 409)) throw error;
		} finally {
			sending = undefined;
		}
	}

	/** Videos that were sent leave the list, so that trying again only sends the rest. */
	async function sendVideos() {
		const only = videos.length === 1;
		while (videos.length > 1) {
			await sendVideo(videos[0]);
			pending.videos = videos.slice(1);
		}
		await sendVideo(videos[0]);
		await goto(only ? `/video-analytics/${videos[0].id}` : '/video-analytics');
		pending.videos = [];
	}
</script>

<Page {title} {back}>
	{#if loadError}
		<p class="notice notice-danger" role="alert">{loadError}</p>
	{:else if !camera && !isVideo}
		<p class="text-muted-foreground">Loading</p>
	{:else}
		<div class="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
			<DrawingArea {editor} {width} {height}>
				{#if videos.length > 0 && isVideo}
					<VideoPreview file={videos[0].file} bind:width bind:height />
				{:else if camera}
					<LivePicture
						path="/api/cameras/{id}/preview-stream"
						alt="Picture of {camera.name}"
						bind:width
						bind:height
					/>
				{/if}
			</DrawingArea>

			<div class="grid content-start gap-6">
				{#if videos.length > 1 && isVideo}
					<section>
						<h2 class="section-title mb-2">{plural(videos.length, 'video')}, same settings</h2>
						<ul class="max-h-40 divide-y overflow-y-auto rounded-md border">
							{#each videos as video (video.id)}
								<li class="truncate px-3 py-2" title={video.file.name}>{video.file.name}</li>
							{/each}
						</ul>
					</section>
				{/if}

				<section class="grid gap-2">
					<h2 class="section-title">Zones</h2>
					{#if editor.zones.length > 0}
						<ZoneList
							zones={editor.zones}
							bind:selectedId={editor.selectedId}
							{classes}
							onchange={editor.change}
							ondelete={editor.remove}
						/>
					{:else}
						<p class="text-muted-foreground">
							Without zones, objects are counted in the whole picture.
						</p>
						<div class="field">
							Objects to count
							<ClassPicker
								{classes}
								selected={pictureClasses}
								onchange={(names) => (pictureClasses = names)}
							/>
						</div>
					{/if}
				</section>

				<section class="grid gap-3">
					<h2 class="section-title">Detection</h2>
					{#if models.loaded && model}
						<DetectionSettings models={models.list} bind:model bind:fps bind:confidence />
					{:else if models.error}
						<p class="notice notice-danger" role="alert">{models.error}</p>
					{:else}
						<p class="text-muted-foreground">Loading</p>
					{/if}
				</section>

				{#if save.error}<p class="notice notice-danger" role="alert">{save.error}</p>{/if}
				{#if sending}
					<div role="status">
						<p class="truncate">Uploading {sending.name}</p>
						<Progress class="mt-2" label="Upload" value={sending.percent} />
						<p class="note mt-1">
							{sending.percent}%{videos.length > 1 ? `, ${videos.length - 1} more` : ''}
						</p>
					</div>
				{/if}
				<button
					class="btn btn-primary"
					disabled={save.busy || !isInstalled || editor.draft.length > 0}
					onclick={() => save.run(isVideo ? sendVideos : saveCamera)}
				>
					{isVideo ? `Process ${plural(videos.length, 'video')}` : 'Save and start'}
				</button>
			</div>
		</div>
	{/if}
</Page>

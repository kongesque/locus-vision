<script lang="ts">
	import { beforeNavigate, goto } from '$app/navigation';
	import { page } from '$app/state';
	import { Action } from '#lib/action.svelte.ts';
	import { api, errorMessage, upload } from '#lib/api.ts';
	import { refreshCameras } from '#lib/cameras.svelte.ts';
	import CameraPreview from '#lib/components/cameras/camera-preview.svelte';
	import ClassPicker from '#lib/components/editor/class-picker.svelte';
	import DetectionSettings from '#lib/components/editor/detection-settings.svelte';
	import DrawingArea from '#lib/components/editor/drawing-area.svelte';
	import { ZoneEditor } from '#lib/components/editor/editor.svelte.ts';
	import VideoPreview from '#lib/components/editor/video-preview.svelte';
	import ZoneList from '#lib/components/editor/zone-list.svelte';
	import Empty from '#lib/components/empty.svelte';
	import Page from '#lib/components/page.svelte';
	import Progress from '#lib/components/progress.svelte';
	import { plural } from '#lib/format.ts';
	import { Models } from '#lib/models.svelte.ts';
	import { chosen } from '#lib/chosen-videos.svelte.ts';
	import type { Camera, VideoTask } from '#lib/types.ts';
	import { USUAL_CLASSES } from '#lib/zones.ts';
	import { onMount } from 'svelte';

	const VIDEO_FPS = 12;

	/** A camera, or "videos" for the files that were chosen on the page before */
	const id = page.params.taskId!;
	const isVideo = id === 'videos';
	const models = new Models();
	const editor = new ZoneEditor();
	const save = new Action();

	let camera = $state.raw<Camera>();
	let loadError = $state('');
	let previewFailed = $state(false);
	let width = $state(0);
	let height = $state(0);
	let model = $state('');
	let fps = $state(VIDEO_FPS);
	let confidence = $state(0.25);
	let smallObjects = $state(false);
	/** Objects to count when there are no zones, once they are chosen */
	let pictureClasses = $state.raw<string[]>();
	let classes = $state.raw<string[]>([]);
	/** Name and progress of the file that is being sent */
	let sending = $state<{ name: string; percent: number }>();

	const chosenModel = $derived(models.list.find((m) => m.name === model));
	const isInstalled = $derived(chosenModel?.installed ?? false);
	const isActive = $derived(camera?.status === 'active');
	const title = $derived(
		isVideo
			? 'Process videos'
			: camera
				? `${isActive ? 'Edit zones ·' : 'Set up'} ${camera.name}`
				: 'Camera setup'
	);
	const back = $derived(
		isVideo
			? { href: '/video-analytics', label: 'Videos' }
			: isActive
				? { href: `/livestream/${id}`, label: 'Live camera' }
				: { href: '/livestream', label: 'Cameras' }
	);
	const ready = $derived(isVideo ? chosen.files.length > 0 : Boolean(camera));
	const error = $derived(save.error || loadError);

	onMount(async () => {
		if (isVideo) return;
		try {
			camera = await api<Camera>(`/api/cameras/${id}`);
			editor.zones = camera.zones;
			if (isActive && camera.zones.length === 0) pictureClasses = camera.classes;
			model = camera.model_name;
			fps = camera.fps;
			confidence = camera.confidence_threshold;
			smallObjects = camera.small_objects;
		} catch (error) {
			loadError = errorMessage(error);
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
				if (name !== model) return;
				classes = names;
				// A model that knows none of them counts all it finds.
				editor.classes = USUAL_CLASSES.filter((usual) => names.includes(usual));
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
			zones: editor.zones,
			// Zones have their own classes.
			classes: editor.zones.length > 0 ? [] : (pictureClasses ?? editor.classes),
			model_name: model,
			fps,
			confidence_threshold: confidence,
			small_objects: smallObjects && !chosenModel?.custom
		};
	}

	async function saveCamera() {
		const json = { ...settings(), status: 'active' };
		await api(`/api/cameras/${id}`, { method: 'PUT', json });
		refreshCameras();
		await goto(`/livestream/${id}`);
	}

	async function sendVideo(file: File) {
		sending = { name: file.name, percent: 0 };
		try {
			const json = { filename: file.name, ...settings() };
			const task = await api<VideoTask>('/api/videos', { method: 'POST', json });
			const onprogress = (percent: number) => (sending = { name: file.name, percent });
			await upload(`/api/videos/${task.id}/file`, file, onprogress, uploads.signal);
			return task.id;
		} finally {
			sending = undefined;
		}
	}

	/** Videos that were sent leave the list, so that trying again only sends the rest. */
	async function sendVideos() {
		const isSingle = chosen.files.length === 1;
		let lastId = '';
		while (chosen.files.length > 0) {
			lastId = await sendVideo(chosen.files[0]);
			// The page shows the last one until it is left.
			if (chosen.files.length === 1) break;
			chosen.files = chosen.files.slice(1);
		}
		await goto(isSingle ? `/video-analytics/${lastId}` : '/video-analytics');
		chosen.files = [];
	}
</script>

<Page {title} {back} full side={ready ? side : undefined} {error} loading={!camera && !isVideo}>
	{#snippet actions()}
		{#if ready}
			<button
				class="btn btn-primary"
				disabled={save.busy || !isInstalled || editor.draft.length > 0}
				onclick={() => save.run(isVideo ? sendVideos : saveCamera)}
			>
				{sending
					? `Uploading ${sending.percent}%`
					: save.busy
						? 'Saving…'
						: isVideo
							? `Process ${plural(chosen.files.length, 'video')}`
							: isActive
								? 'Save changes'
								: 'Start counting'}
			</button>
		{/if}
	{/snippet}

	{#if sending}
		<div class="notice m-4 md:mx-5" role="status">
			<p class="wrap-anywhere">Uploading {sending.name}</p>
			<Progress class="mt-2" label="Upload" value={sending.percent} />
			{#if chosen.files.length > 1}<p class="note mt-1">{chosen.files.length - 1} more</p>{/if}
		</div>
	{/if}
	{#if isVideo && chosen.files.length === 0}
		<Empty text="No videos chosen">
			<p><a class="link" href="/video-analytics">Choose the videos</a> again to process them.</p>
		</Empty>
	{:else if ready}
		<DrawingArea {editor} {width} {height} {previewFailed}>
			{#if isVideo}
				<VideoPreview file={chosen.files[0]} bind:failed={previewFailed} bind:width bind:height />
			{:else if camera}
				<CameraPreview
					path="/api/cameras/{id}/preview"
					alt="Picture of {camera.name}"
					bind:width
					bind:height
				/>
			{/if}
		</DrawingArea>
	{/if}
</Page>

{#snippet side()}
	<div class="bar"><h2 class="font-semibold">Zones</h2></div>
	<div class="grid flex-1 grid-cols-1 content-start gap-8 overflow-y-auto px-4 py-3 md:px-5">
		{#if chosen.files.length > 1}
			<section>
				<h2 class="section-title mb-2">
					{plural(chosen.files.length, 'video')}, same settings
				</h2>
				<ul class="max-h-40 overflow-y-auto">
					{#each chosen.files as file (file)}
						<li class="truncate py-1.5" title={file.name}>{file.name}</li>
					{/each}
				</ul>
			</section>
		{/if}

		<section class="grid grid-cols-1 gap-2">
			{#if editor.zones.length > 0}
				<ZoneList
					zones={editor.zones}
					bind:selectedId={editor.selectedId}
					{classes}
					onchange={editor.change}
					ondelete={editor.remove}
					withLimits={!isVideo}
				/>
			{:else}
				<p class="text-muted-foreground">
					Counting across the whole picture.
					{#if !isVideo}Draw a zone to see how many are inside now and how long they stay.{/if}
				</p>
				<div class="field">
					Objects to count
					<ClassPicker
						{classes}
						selected={pictureClasses ?? editor.classes}
						onchange={(names) => (pictureClasses = names)}
					/>
				</div>
			{/if}
		</section>

		<section class="grid gap-4">
			<h2 class="section-title">Detection</h2>
			{#if models.loaded && model}
				<DetectionSettings
					models={models.list}
					bind:model
					bind:fps
					bind:confidence
					bind:smallObjects
				/>
			{:else if models.error}
				<p class="notice notice-danger" role="alert">{models.error}</p>
			{:else}
				<p class="text-muted-foreground">Loading</p>
			{/if}
		</section>
	</div>
{/snippet}

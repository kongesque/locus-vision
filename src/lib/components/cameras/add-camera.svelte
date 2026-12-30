<script lang="ts">
	import { goto } from '$app/navigation';
	import { Action } from '#lib/action.svelte.ts';
	import { api } from '#lib/api.ts';
	import type { Camera } from '#lib/types.ts';
	import Dialog from '../dialog.svelte';
	import CameraPreview from './camera-preview.svelte';

	interface UsbCamera {
		name: string;
		device: string;
	}

	let { open = $bindable() }: { open: boolean } = $props();

	const NETWORK = 'network';

	let usbCameras = $state<UsbCamera[]>([]);
	/** A USB device, or NETWORK */
	let source = $state(NETWORK);
	let name = $state('');
	let url = $state('');
	/** The address in the preview */
	let tested = $state('');
	let attempt = $state(0);
	const search = new Action();
	const save = new Action();

	const preview = $derived(source === NETWORK ? tested : source);

	$effect(() => {
		if (open) {
			search.run(async () => {
				usbCameras = await api<UsbCamera[]>('/api/cameras/discover');
			});
			return;
		}
		source = NETWORK;
		name = url = tested = '';
		save.reset();
	});

	async function add(e: SubmitEvent) {
		e.preventDefault();
		const address = source === NETWORK ? { url: url.trim() } : { device_id: source };
		await save.run(async () => {
			const json = { name: name.trim(), ...address };
			const camera = await api<Camera>('/api/cameras', { method: 'POST', json });
			open = false;
			await goto(`/create/${camera.id}`);
		});
	}
</script>

<Dialog bind:open title="Add camera">
	<form class="grid gap-4" onsubmit={add}>
		<label class="field">
			Name
			<input class="input" bind:value={name} placeholder="Front door" required maxlength="100" />
		</label>
		<label class="field">
			Source
			<select class="input" bind:value={source}>
				<option value={NETWORK}>Network camera</option>
				{#each usbCameras as camera (camera.device)}
					<option value={camera.device}>{camera.name} ({camera.device})</option>
				{/each}
			</select>
			{#if search.busy || search.error || usbCameras.length === 0}
				<span class="note" role="status">
					{#if search.busy}
						Looking for USB cameras
					{:else if search.error}
						{search.error}
					{:else}
						No USB camera found
					{/if}
				</span>
			{/if}
		</label>
		{#if source === NETWORK}
			<div class="flex items-end gap-2">
				<label class="field flex-1">
					Address
					<input
						class="input"
						bind:value={url}
						placeholder="rtsp://192.168.1.10/stream"
						autocapitalize="off"
						spellcheck="false"
						required
					/>
				</label>
				<button
					type="button"
					class="btn"
					disabled={!url.trim()}
					onclick={() => {
						tested = url.trim();
						attempt++;
					}}
				>
					Preview
				</button>
			</div>
		{/if}
		{#if preview && (source !== NETWORK || url.trim() === tested)}
			<div class="screen relative aspect-video">
				{#key `${preview}:${attempt}`}
					<CameraPreview
						path="/api/cameras/preview?source={encodeURIComponent(preview)}"
						alt="Preview"
						retry={false}
					/>
				{/key}
			</div>
		{/if}
		{#if save.error}<p class="notice notice-danger" role="alert">{save.error}</p>{/if}
		<div class="flex justify-end gap-2">
			<button type="button" class="btn" onclick={() => (open = false)}>Cancel</button>
			<button class="btn btn-primary" disabled={save.busy}>Continue</button>
		</div>
	</form>
</Dialog>

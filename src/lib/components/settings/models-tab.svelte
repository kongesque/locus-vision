<script lang="ts">
	import { Action } from '#lib/action.svelte.ts';
	import { api } from '#lib/api.ts';
	import { Models } from '#lib/models.svelte.ts';
	import type { Model } from '#lib/types.ts';
	import { untrack } from 'svelte';
	import ConfirmDialog from '../confirm-dialog.svelte';
	import ModelDownload from '../model-download.svelte';

	let { editable }: { editable: boolean } = $props();

	const models = new Models(untrack(() => editable));
	const upload = new Action();
	let input = $state<HTMLInputElement>();
	let selected = $state.raw<Model>();
	let deleting = $state(false);

	function uploadModel() {
		const file = input?.files?.[0];
		if (!file) return;
		const name = file.name
			.replace(/\.onnx$/i, '')
			.replace(/[^\w-]/g, '_')
			.replace(/^-+/, '');
		input!.value = '';
		upload.run(async () => {
			await api(`/api/models/${name}`, { method: 'PUT', file, noTimeout: true });
			await models.load();
		});
	}
</script>

{#if models.error}
	<p class="notice notice-danger" role="alert">{models.error}</p>
{:else if !models.loaded}
	<p class="py-4 text-muted-foreground">Loading</p>
{:else}
	<div class="settings">
		{#each models.list as model (model.name)}
			<div class="setting">
				<div class="min-w-0 flex-1 wrap-anywhere">
					{model.label}
					<span class="note">
						{model.size_mb} MB{model.name === models.defaultName ? ' · Default' : ''}
					</span>
				</div>
				{#if model.installed && editable}
					<button
						class="btn"
						aria-label="Delete {model.label}"
						onclick={() => {
							selected = model;
							deleting = true;
						}}
					>
						Delete
					</button>
				{:else if editable}
					<ModelDownload {models} name={model.name} label={model.label} />
				{:else}
					<span class="text-muted-foreground">
						{model.installed ? 'Installed' : 'Not installed'}
					</span>
				{/if}
			</div>
		{/each}
		{#if editable}
			<div class="setting">
				<div class="min-w-0 flex-1">
					Your own model
					{#if upload.error}
						<span class="note text-danger" role="alert">{upload.error}</span>
					{:else}
						<span class="note" role="status">
							{upload.done ? 'The model was added.' : 'A YOLO model as an ONNX file'}
						</span>
					{/if}
				</div>
				<input bind:this={input} type="file" accept=".onnx" hidden onchange={uploadModel} />
				<button class="btn" disabled={upload.busy} onclick={() => input?.click()}>
					{upload.busy ? 'Uploading' : 'Upload'}
				</button>
			</div>
		{/if}
	</div>
{/if}

<ConfirmDialog
	bind:open={deleting}
	title="Delete model"
	text={`${selected?.label} will be deleted. Cameras that use it stop working until you choose another one.`}
	button="Delete model"
	onconfirm={async () => {
		await api(`/api/models/${selected!.name}`, { method: 'DELETE' });
		await models.load();
	}}
/>

<script lang="ts">
	import { Action } from '#lib/action.svelte.ts';
	import { api } from '#lib/api.ts';
	import { Models } from '#lib/models.svelte.ts';
	import type { Model } from '#lib/types.ts';
	import { untrack } from 'svelte';
	import ConfirmDialog from '../confirm-dialog.svelte';
	import FormResult from '../form-result.svelte';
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

<section class="grid gap-3">
	<p class="text-muted-foreground">
		A detection model finds the objects in the picture. Small models are faster, large ones find
		more.
	</p>
	{#if models.error}
		<p class="notice notice-danger" role="alert">{models.error}</p>
	{:else if !models.loaded}
		<p class="text-muted-foreground">Loading</p>
	{:else}
		<div class="table-frame">
			<table class="table">
				<thead>
					<tr>
						<th>Model</th>
						<th class="number">Size</th>
						<th><span class="sr-only">Actions</span></th>
					</tr>
				</thead>
				<tbody>
					{#each models.list as model (model.name)}
						<tr>
							<td class="wrap-anywhere">
								{model.label}
								{#if model.name === models.defaultName}<span class="note">Default</span>{/if}
							</td>
							<td class="number whitespace-nowrap">{model.size_mb} MB</td>
							<td>
								<div class="flex justify-end">
									{#if model.installed && editable}
										<button
											class="btn btn-quiet"
											aria-label="Delete {model.label}"
											onclick={() => {
												selected = model;
												deleting = true;
											}}
										>
											Delete
										</button>
									{:else if model.installed}
										Installed
									{:else if editable}
										<ModelDownload {models} name={model.name} label={model.label} />
									{:else}
										<span class="text-muted-foreground">Not installed</span>
									{/if}
								</div>
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{/if}
</section>

{#if editable}
	<section class="card grid gap-3">
		<h2 class="section-title">Your own model</h2>
		<p class="text-muted-foreground">
			A YOLO model as an ONNX file, for example to find other objects than the ones above.
		</p>
		<FormResult action={upload} done="The model was added" />
		<input bind:this={input} type="file" accept=".onnx" hidden onchange={uploadModel} />
		<button class="btn justify-self-start" disabled={upload.busy} onclick={() => input?.click()}>
			{upload.busy ? 'Uploading' : 'Upload model'}
		</button>
	</section>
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

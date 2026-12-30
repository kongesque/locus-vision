<script lang="ts">
	import { Models } from '#lib/models.svelte.ts';
	import { settings } from '#lib/settings.svelte.ts';
	import ModelDownload from './model-download.svelte';

	/** Offers the default model until one is installed. Nothing can be detected without. */
	const models = new Models();

	const model = $derived(models.list.find((m) => m.name === models.defaultName));
</script>

{#if models.loaded && !model?.installed}
	<div class="notice row">
		{#if model}
			<p>
				Locus needs a detection model to find objects. The default is {model.label} ({model.size_mb} MB).
			</p>
			<ModelDownload {models} name={model.name} label={model.label} />
		{:else}
			<p>
				The default detection model is missing.
				<button class="link" onclick={() => (settings.tab = 'models')}>Choose another one</button>
			</p>
		{/if}
	</div>
{/if}

<script lang="ts">
	import { settings } from '#lib/settings.svelte.ts';
	import type { Model } from '#lib/types.ts';

	interface Props {
		models: Model[];
		model: string;
		fps: number;
		/** 0 to 1 */
		confidence: number;
	}

	let {
		models,
		model = $bindable(),
		fps = $bindable(),
		confidence = $bindable()
	}: Props = $props();

	const isInstalled = $derived(models.some((m) => m.name === model && m.installed));
	const choices = $derived(models.filter((m) => m.installed || m.name === model));
	const isKnown = $derived(models.some((m) => m.name === model));
</script>

<label class="field">
	Model
	<select class="input" bind:value={model} aria-describedby="fps-note">
		{#if !isKnown}<option value={model}>{model}</option>{/if}
		{#each choices as choice (choice.name)}
			<option value={choice.name}>{choice.label}</option>
		{/each}
	</select>
</label>
{#if !isInstalled}
	<p class="notice">
		This model is not installed.
		<button class="link" onclick={() => (settings.tab = 'models')}>
			Install it in the settings
		</button> or choose another one.
	</p>
{/if}
<label class="field">
	<span class="flex justify-between">
		Frames per second <span>{fps}</span>
	</span>
	<input type="range" min="1" max="60" bind:value={fps} aria-describedby="fps-note" />
	<span id="fps-note" class="note">
		Smaller models and lower frame rates use less processing power.
	</span>
</label>
<label class="field">
	<span class="flex justify-between">
		Minimum confidence <span>{Math.round(confidence * 100)}%</span>
	</span>
	<input type="range" min="0.05" max="0.95" step="0.05" bind:value={confidence} />
	<span class="note">Higher values skip more uncertain detections.</span>
</label>

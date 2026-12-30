<script lang="ts">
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
	<select class="input" bind:value={model} aria-describedby="model-note">
		{#if !isKnown}<option value={model}>{model}</option>{/if}
		{#each choices as choice (choice.name)}
			<option value={choice.name}>{choice.label}</option>
		{/each}
	</select>
</label>
{#if !isInstalled}
	<p class="notice">
		This model is not installed.
		<a class="link" href="/settings?tab=models">Install it in the settings</a> or choose another one.
	</p>
{/if}
<label class="field">
	<span class="flex justify-between">
		Frames per second <span class="tabular-nums">{fps}</span>
	</span>
	<input type="range" min="1" max="60" bind:value={fps} />
</label>
<p id="model-note" class="note">
	Smaller models and fewer frames need less computing power. All cameras and videos share it.
</p>
<label class="field">
	<span class="flex justify-between">
		Minimum confidence <span class="tabular-nums">{Math.round(confidence * 100)}%</span>
	</span>
	<input type="range" min="0.05" max="0.95" step="0.05" bind:value={confidence} />
	<span class="note">Higher finds fewer wrong objects, but misses more.</span>
</label>

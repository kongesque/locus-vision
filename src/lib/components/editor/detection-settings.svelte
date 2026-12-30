<script lang="ts">
	import { settings } from '#lib/settings.svelte.ts';
	import type { Model } from '#lib/types.ts';

	interface Props {
		models: Model[];
		model: string;
		fps: number;
		/** 0 to 1 */
		confidence: number;
		smallObjects: boolean;
	}

	let {
		models,
		model = $bindable(),
		fps = $bindable(),
		confidence = $bindable(),
		smallObjects = $bindable()
	}: Props = $props();

	const chosen = $derived(models.find((m) => m.name === model));
	const choices = $derived(models.filter((m) => m.installed || m.name === model));
</script>

{#if choices.length > 1 || !chosen}
	<label class="field">
		Model
		<select class="input" bind:value={model}>
			{#if !chosen}<option value={model}>{model}</option>{/if}
			{#each choices as choice (choice.name)}
				<option value={choice.name}>{choice.label}</option>
			{/each}
		</select>
	</label>
{/if}
{#if !chosen?.installed}
	<p class="notice">
		The detection model is not installed.
		<button class="link" onclick={() => (settings.tab = 'models')}>
			Install it in the settings
		</button>
	</p>
{/if}
{#if chosen && !chosen.custom}
	<label class="field">
		<span class="check">
			<input type="checkbox" bind:checked={smallObjects} aria-describedby="small-note" />
			Small or distant objects
		</span>
		<span id="small-note" class="note"> Finds more of them, but uses more processing power. </span>
	</label>
{/if}
<label class="field">
	<span class="flex justify-between">
		Frames per second <span>{fps}</span>
	</span>
	<input type="range" min="1" max="60" bind:value={fps} aria-describedby="fps-note" />
	<span id="fps-note" class="note"> Lower frame rates use less processing power. </span>
</label>
<label class="field">
	<span class="flex justify-between">
		Minimum confidence <span>{Math.round(confidence * 100)}%</span>
	</span>
	<input type="range" min="0.05" max="0.95" step="0.05" bind:value={confidence} />
	<span class="note">Higher values skip more uncertain detections.</span>
</label>

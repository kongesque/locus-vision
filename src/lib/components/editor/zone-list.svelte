<script lang="ts">
	import Icon from '#lib/components/icon.svelte';
	import type { Direction, Zone } from '#lib/types.ts';
	import ClassPicker from './class-picker.svelte';

	interface Props {
		zones: Zone[];
		selectedId: string | null;
		classes: string[];
		onchange: (id: string, change: Partial<Zone>) => void;
		ondelete: (id: string) => void;
		/** Videos have no limits, because nobody waits for the alert. */
		withLimits: boolean;
	}

	let {
		zones,
		selectedId = $bindable(),
		classes,
		onchange,
		ondelete,
		withLimits
	}: Props = $props();
</script>

<ul>
	{#each zones as zone (zone.id)}
		{const isOpen = $derived(zone.id === selectedId)}
		<li>
			<div class="flex items-center gap-1">
				<button
					class="flex min-h-11 min-w-0 flex-1 items-center gap-2 text-left md:min-h-9"
					aria-expanded={isOpen}
					onclick={() => (selectedId = isOpen ? null : zone.id)}
				>
					<span class="size-2 shrink-0 rounded-xs" style:background-color={zone.color}></span>
					<span class={['truncate', isOpen && 'font-medium']}>{zone.name}</span>
					<span class="note ml-auto max-w-1/2 truncate">
						{zone.classes.join(', ') || 'All objects'}
					</span>
				</button>
				<button
					class="btn btn-quiet btn-icon -mr-2"
					aria-label="Delete {zone.name}"
					title="Delete"
					onclick={() => ondelete(zone.id)}
				>
					<Icon name="x" />
				</button>
			</div>
			{#if isOpen}
				<div class="grid gap-3 pt-1 pb-5">
					<label class="field">
						Name
						<input
							class="input"
							value={zone.name}
							maxlength="50"
							onchange={(e) => {
								const name = e.currentTarget.value.trim();
								if (name) onchange(zone.id, { name });
								else e.currentTarget.value = zone.name;
							}}
						/>
					</label>
					{#if zone.type === 'line'}
						<label class="field">
							Allowed direction
							<select
								class="input"
								value={zone.direction}
								onchange={(e) =>
									onchange(zone.id, { direction: e.currentTarget.value as Direction })}
							>
								<option value="both">Both</option>
								<option value="in">Only in</option>
								<option value="out">Only out</option>
							</select>
							<span class="note">
								In and out are counted apart.{zone.direction === 'both'
									? ''
									: ' The other direction is reported as wrong way.'}
							</span>
						</label>
					{:else if withLimits}
						<label class="field">
							Alert when there are more than
							<input
								class="input"
								type="number"
								min="0"
								step="1"
								placeholder="No limit"
								value={zone.max_objects ?? ''}
								onchange={(e) => {
									const value = e.currentTarget.valueAsNumber;
									onchange(zone.id, { max_objects: value >= 0 ? Math.floor(value) : null });
								}}
							/>
							<span class="note">
								For at least 5 seconds. The alert is an event, and goes to the webhook in Settings.
							</span>
						</label>
					{/if}
					<div class="field">
						Objects to count
						<ClassPicker
							{classes}
							selected={zone.classes}
							onchange={(names) => onchange(zone.id, { classes: names })}
						/>
					</div>
				</div>
			{/if}
		</li>
	{/each}
</ul>

<script lang="ts">
	import X from '@lucide/svelte/icons/x';
	import type { Direction, Zone } from '$lib/types';
	import ClassPicker from './class-picker.svelte';

	interface Props {
		zones: Zone[];
		selectedId: string | null;
		classes: string[];
		onchange: (id: string, change: Partial<Zone>) => void;
		ondelete: (id: string) => void;
	}

	let { zones, selectedId = $bindable(), classes, onchange, ondelete }: Props = $props();
</script>

<ul class="divide-y rounded-md border">
	{#each zones as zone (zone.id)}
		{@const isOpen = zone.id === selectedId}
		<li>
			<div class="flex items-center gap-1 pr-1">
				<button
					class="flex min-w-0 flex-1 items-center gap-2 rounded-md px-3 py-2 text-left"
					aria-expanded={isOpen}
					onclick={() => (selectedId = isOpen ? null : zone.id)}
				>
					<span class="size-2.5 shrink-0" style:background-color={zone.color}></span>
					<span class={['truncate', isOpen && 'font-medium']}>{zone.name}</span>
					<span class="note ml-auto max-w-1/2 truncate">
						{zone.classes.join(', ') || 'All objects'}
					</span>
				</button>
				<button
					class="btn btn-quiet w-8"
					aria-label="Delete {zone.name}"
					title="Delete"
					onclick={() => ondelete(zone.id)}
				>
					<X />
				</button>
			</div>
			{#if isOpen}
				<div class="grid gap-3 px-3 pt-1 pb-3">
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
								<option value="in">A to B</option>
								<option value="out">B to A</option>
							</select>
							<span class="note">
								All crossings are counted.{zone.direction === 'both'
									? ''
									: ' The other direction is reported as wrong way.'}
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

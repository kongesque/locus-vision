<script lang="ts">
	interface Props {
		/** Everything the model can find */
		classes: string[];
		/** Empty: all */
		selected: string[];
		onchange: (selected: string[]) => void;
	}

	let { classes, selected, onchange }: Props = $props();
	let search = $state('');

	/** Also the ones another model knew, so they can be removed. */
	const all = $derived([...selected.filter((name) => !classes.includes(name)), ...classes]);
	const shown = $derived(all.filter((name) => name.toLowerCase().includes(search.toLowerCase())));

	function toggle(name: string) {
		onchange(
			selected.includes(name) ? selected.filter((other) => other !== name) : [...selected, name]
		);
	}
</script>

<details class="rounded-lg border border-input">
	<summary class="rounded-lg px-3 py-1.5 wrap-anywhere">
		{selected.length > 0 ? selected.join(', ') : 'All objects'}
	</summary>
	<div class="grid gap-2 border-t p-2">
		<div class="flex gap-1">
			<input
				class="input h-8"
				type="search"
				placeholder="Search"
				aria-label="Search objects"
				bind:value={search}
			/>
			<button class="btn btn-quiet" disabled={selected.length === 0} onclick={() => onchange([])}>
				All objects
			</button>
		</div>
		<div class="grid max-h-48 grid-cols-2 gap-x-2 overflow-y-auto">
			{#each shown as name (name)}
				<label class="check py-1">
					<input type="checkbox" checked={selected.includes(name)} onchange={() => toggle(name)} />
					<span class="truncate">{name}</span>
				</label>
			{:else}
				<p class="note col-span-2">Nothing found</p>
			{/each}
		</div>
	</div>
</details>

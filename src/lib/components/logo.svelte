<script lang="ts">
	import type { ClassValue } from 'svelte/elements';

	let { class: className }: { class?: ClassValue } = $props();
</script>

<svg class={className} viewBox="-128 -128 256 256" fill="currentColor" aria-hidden="true">
	<circle r="30" fill="none" stroke="currentColor" stroke-width="20" />
	{#each [0, 90, 180, 270] as angle (angle)}
		<path
			transform="rotate({angle})"
			d="M-64.5-92.8A113 113 0 0 1 64.5-92.8L53-81.2A97 97 0 0 0-53-81.2ZM-37-65.3A75 75 0 0 1 37-65.3L23.6-51.9A57 57 0 0 0-23.6-51.9Z"
		/>
	{/each}
</svg>

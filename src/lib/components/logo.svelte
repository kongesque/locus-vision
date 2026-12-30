<script lang="ts">
	import type { ClassValue } from 'svelte/elements';

	let { class: className }: { class?: ClassValue } = $props();
</script>

<!-- A tracked object, the dot, on a counting line, the gap. -->
<svg class={className} viewBox="-32 -32 64 64" fill="currentColor" aria-hidden="true">
	<circle r="10" />
	<path
		d="M3.5-27.78A28 28 0 0 1 3.5 27.78V18.67A19 19 0 0 0 3.5-18.67ZM-3.5-27.78A28 28 0 0 0-3.5 27.78V18.67A19 19 0 0 1-3.5-18.67Z"
	/>
</svg>

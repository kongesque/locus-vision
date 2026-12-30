<script lang="ts">
	import { onMount } from 'svelte';
	import { applyTheme } from '$lib/theme';
	import './layout.css';

	let { children } = $props();

	onMount(() => {
		const system = matchMedia('(prefers-color-scheme: dark)');
		system.addEventListener('change', applyTheme);
		return () => system.removeEventListener('change', applyTheme);
	});
</script>

{@render children()}

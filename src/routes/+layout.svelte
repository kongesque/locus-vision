<script lang="ts">
	import { applyTheme } from '#lib/theme.ts';
	import './layout.css';

	let { children } = $props();

	$effect(() => {
		applyTheme();
		const system = matchMedia('(prefers-color-scheme: light)');
		system.addEventListener('change', applyTheme);
		return () => system.removeEventListener('change', applyTheme);
	});
</script>

{@render children()}

<script lang="ts">
	import Sidebar from '#lib/components/sidebar.svelte';

	let { children } = $props();
</script>

<div class="md:flex">
	<Sidebar />
	<main class="min-w-0 flex-1">
		{@render children()}
	</main>
</div>

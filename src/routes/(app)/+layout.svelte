<script lang="ts">
	import Sidebar from '$lib/components/sidebar.svelte';
	import { untrack } from 'svelte';

	let { data, children } = $props();
	let sidebarOpen = $state(untrack(() => data.sidebarOpen));
</script>

<div class="md:flex">
	<Sidebar bind:open={sidebarOpen} />
	<main class="min-w-0 flex-1">
		{@render children()}
	</main>
</div>

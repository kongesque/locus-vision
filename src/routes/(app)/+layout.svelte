<script lang="ts">
	import Sidebar from '#lib/components/sidebar.svelte';

	let { children } = $props();
</script>

<a
	class="btn btn-primary sr-only z-30 focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
	href="#main"
>
	Skip to content
</a>
<div class="md:flex">
	<Sidebar />
	<main id="main" class="min-w-0 flex-1" tabindex="-1">
		{@render children()}
	</main>
</div>

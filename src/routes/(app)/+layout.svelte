<script lang="ts">
	import { page } from '$app/state';
	import Sidebar from '#lib/components/sidebar.svelte';

	import { loadCameras } from '#lib/cameras.svelte.ts';

	let { children } = $props();

	// The Cameras page loads them itself. Without them, only the names in the sidebar are missing.
	if (page.url.pathname !== '/livestream') loadCameras().catch(() => {});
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

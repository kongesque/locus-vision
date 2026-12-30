<script lang="ts">
	import { page } from '$app/state';
	import { refreshCameras } from '#lib/cameras.svelte.ts';
	import SettingsDialog from '#lib/components/settings/settings-dialog.svelte';
	import Sidebar from '#lib/components/sidebar.svelte';

	let { data, children } = $props();

	// These pages load them themselves.
	if (!['/livestream', '/analytics'].includes(page.url.pathname)) refreshCameras();
</script>

<a
	class="btn btn-primary sr-only z-30 focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:px-3"
	href="#main"
>
	Skip to content
</a>
<div class="md:flex">
	<Sidebar />
	<main id="main" class="min-w-0 flex-1" tabindex="-1">
		<!-- A new page for each camera, also when only the ID in the address changes. -->
		{#key page.params.taskId}{@render children()}{/key}
	</main>
</div>
<SettingsDialog user={data.user} />

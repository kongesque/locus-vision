<script lang="ts">
	import { page } from '$app/state';
</script>

<svelte:head>
	<title>Error · Locus</title>
</svelte:head>

<main class="mx-auto flex min-h-svh max-w-sm flex-col justify-center gap-4 p-6">
	<h1 class="page-title">
		{page.status === 404 ? 'Page not found' : (page.error?.message ?? 'Something went wrong')}
	</h1>
	<p><a class="link" href="/">Back to the overview</a></p>
</main>

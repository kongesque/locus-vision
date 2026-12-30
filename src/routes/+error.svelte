<script lang="ts">
	import { page } from '$app/state';
	import { poll } from '#lib/poll.ts';

	const isUnreachable = $derived(page.status === 503);
	const title = $derived(page.status === 404 ? 'Page not found' : page.error?.message);

	$effect(() => {
		if (!isUnreachable) return;
		return poll(async () => {
			const { ok } = await fetch('/api/health');
			if (ok) window.location.reload();
		}, 5000);
	});
</script>

<svelte:head>
	<title>{title} · Locus</title>
</svelte:head>

<main class="mx-auto flex min-h-svh max-w-sm flex-col justify-center gap-2 p-6">
	<h1 class="page-title">{title}</h1>
	{#if isUnreachable}
		<p class="text-muted-foreground">This page continues as soon as the server answers.</p>
	{:else}
		<p><a class="link" href="/">Back to your cameras</a></p>
	{/if}
</main>

<script lang="ts">
	import Icon from '#lib/components/icon.svelte';
	import type { Snippet } from 'svelte';

	interface Props {
		title: string;
		/** The page above this one */
		back?: { href: string; label: string };
		/** Shown next to the title */
		status?: Snippet;
		/** Buttons on the right */
		actions?: Snippet;
		children: Snippet;
	}

	let { title, back, status, actions, children }: Props = $props();
</script>

<svelte:head>
	<title>{title} · Locus</title>
</svelte:head>

<div
	class="mx-auto flex max-w-[90rem] min-w-0 flex-col gap-5 px-4 py-5 md:gap-6 md:px-6 md:py-7 xl:px-8"
>
	<header class="grid gap-3 border-b pb-3 sm:flex sm:flex-wrap sm:items-end sm:justify-between">
		<div class="min-w-0">
			{#if back}
				<a class="btn btn-quiet mb-0.5 -ml-2" href={back.href} aria-label="Back to {back.label}">
					<Icon name="chevron-left" />
					{back.label}
				</a>
			{/if}
			<div class="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
				<h1 class="page-title wrap-anywhere">{title}</h1>
				{@render status?.()}
			</div>
		</div>
		{#if actions}
			<div class="flex min-w-0 flex-wrap items-center gap-2 empty:hidden">{@render actions()}</div>
		{/if}
	</header>
	{@render children()}
</div>

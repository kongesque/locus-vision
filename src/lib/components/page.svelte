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

<div class="mx-auto flex max-w-[90rem] flex-col gap-6 p-4 md:px-8 md:py-6">
	<header class="row min-h-8">
		<div class="flex min-w-0 items-center gap-1">
			{#if back}
				<a
					class="btn btn-quiet btn-icon -ml-2"
					href={back.href}
					aria-label="Back to {back.label}"
					title={back.label}
				>
					<Icon name="chevron-left" />
				</a>
			{/if}
			<div class="flex min-w-0 flex-wrap items-center gap-x-3">
				<h1 class="page-title wrap-anywhere">{title}</h1>
				{@render status?.()}
			</div>
		</div>
		{#if actions}
			<div class="flex flex-wrap items-center gap-2">{@render actions()}</div>
		{/if}
	</header>
	{@render children()}
</div>

<script lang="ts">
	import ArrowLeft from '@lucide/svelte/icons/arrow-left';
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

<div class="mx-auto flex max-w-7xl flex-col gap-6 p-4 md:p-6">
	<header class="row min-h-9">
		<div class="min-w-0">
			{#if back}
				<a class="link mb-1 inline-flex items-center gap-1 text-xs" href={back.href}>
					<ArrowLeft class="size-3" aria-hidden="true" />{back.label}
				</a>
			{/if}
			<div class="flex flex-wrap items-center gap-x-3">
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

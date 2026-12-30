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
		/** The content reaches the edges of the window. */
		full?: boolean;
		/** A second pane on the right. Then the page is as high as the window. */
		side?: Snippet;
		error?: string;
		loading?: boolean;
		children: Snippet;
	}

	let { title, back, status, actions, full, side, error, loading, children }: Props = $props();
</script>

<svelte:head>
	<title>{title} · Locus</title>
</svelte:head>

<div class={['grid grid-cols-1', side && 'lg:h-dvh lg:grid-cols-[minmax(0,1fr)_21rem]']}>
	<div class={['flex min-w-0 flex-col', side ? 'lg:min-h-0' : 'min-h-dvh']}>
		<header class="bar sticky top-0 z-10 bg-background max-md:pl-13">
			<div class="flex min-w-0 flex-1 items-center gap-2">
				{#if back}
					<a
						class="btn btn-quiet btn-icon -ml-2"
						href={back.href}
						aria-label="Back to {back.label}"
					>
						<Icon name="chevron-left" />
					</a>
				{/if}
				<h1 class="truncate font-semibold" {title}>{title}</h1>
				{@render status?.()}
			</div>
			{@render actions?.()}
		</header>
		<div class={['flex min-w-0 flex-1 flex-col', full ? 'min-h-0' : 'gap-5 p-4 md:gap-6 md:p-5']}>
			{#if error}
				<p class={['notice notice-danger', full && 'm-4 md:mx-5']} role="alert">{error}</p>
			{/if}
			{#if loading && !error}
				<p class="m-auto text-muted-foreground" role="status">Loading</p>
			{/if}
			{@render children()}
		</div>
	</div>
	{#if side}
		<aside class="flex min-h-0 min-w-0 flex-col max-lg:border-t lg:border-l">
			{@render side()}
		</aside>
	{/if}
</div>

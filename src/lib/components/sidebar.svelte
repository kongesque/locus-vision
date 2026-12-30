<script lang="ts">
	import { page } from '$app/state';
	import ChartColumn from '@lucide/svelte/icons/chart-column';
	import Cpu from '@lucide/svelte/icons/cpu';
	import Film from '@lucide/svelte/icons/film';
	import House from '@lucide/svelte/icons/house';
	import Menu from '@lucide/svelte/icons/menu';
	import PanelLeft from '@lucide/svelte/icons/panel-left';
	import Settings from '@lucide/svelte/icons/settings';
	import Video from '@lucide/svelte/icons/video';
	import X from '@lucide/svelte/icons/x';
	import Logo from './logo.svelte';

	let { open = $bindable() }: { open: boolean } = $props();

	const links = [
		{ href: '/', label: 'Overview', icon: House },
		{ href: '/livestream', label: 'Cameras', icon: Video },
		{ href: '/video-analytics', label: 'Videos', icon: Film },
		{ href: '/analytics', label: 'Analytics', icon: ChartColumn },
		{ href: '/system', label: 'System', icon: Cpu },
		{ href: '/settings', label: 'Settings', icon: Settings }
	];
	const YEAR = 60 * 60 * 24 * 365;

	let menu = $state<HTMLDialogElement>();

	function isCurrent(href: string): boolean {
		const path = page.url.pathname;
		return path === href || (href !== '/' && path.startsWith(`${href}/`));
	}

	function toggle() {
		open = !open;
		document.cookie = `sidebar:state=${open}; path=/; max-age=${YEAR}; samesite=lax`;
	}
</script>

{#snippet nav(withText: boolean)}
	<nav aria-label="Main">
		<ul class="grid gap-1">
			{#each links as { href, label, icon: Icon } (href)}
				<li>
					<a
						{href}
						class={[
							'flex h-9 items-center gap-3 rounded-md px-2.5 hover:bg-muted',
							isCurrent(href) ? 'bg-muted font-medium' : 'text-muted-foreground'
						]}
						aria-current={isCurrent(href) ? 'page' : undefined}
						aria-label={withText ? undefined : label}
						title={withText ? undefined : label}
						onclick={() => menu?.close()}
					>
						<Icon class="size-4 shrink-0" aria-hidden="true" />
						{#if withText}{label}{/if}
					</a>
				</li>
			{/each}
		</ul>
	</nav>
{/snippet}

<aside
	class={[
		'sticky top-0 hidden h-dvh shrink-0 flex-col gap-4 border-r p-2 md:flex',
		open ? 'w-52' : 'w-[3.3rem]'
	]}
>
	<div class="flex h-9 items-center gap-2.5 px-2 font-semibold">
		<Logo class="size-5 shrink-0" />
		{#if open}Locus{/if}
	</div>
	{@render nav(open)}
	<button
		class="btn btn-quiet mt-auto w-9"
		onclick={toggle}
		aria-expanded={open}
		aria-label={open ? 'Collapse the sidebar' : 'Expand the sidebar'}
		title={open ? 'Collapse' : 'Expand'}
	>
		<PanelLeft />
	</button>
</aside>

<div class="sticky top-0 z-10 flex h-12 items-center gap-2 border-b bg-background px-2 md:hidden">
	<button class="btn btn-quiet w-9" aria-label="Open the menu" onclick={() => menu?.showModal()}>
		<Menu />
	</button>
	<span class="font-semibold">Locus</span>
</div>

<dialog
	bind:this={menu}
	class="h-dvh max-h-none w-64 border-r bg-background p-2 text-foreground backdrop:bg-black/50 md:hidden"
	aria-label="Menu"
	onclick={(e) => e.target === menu && menu.close()}
>
	<div class="mb-3 flex h-9 items-center justify-between pl-2.5 font-semibold">
		Locus
		<button class="btn btn-quiet w-9" aria-label="Close the menu" onclick={() => menu?.close()}>
			<X />
		</button>
	</div>
	{@render nav(true)}
</dialog>

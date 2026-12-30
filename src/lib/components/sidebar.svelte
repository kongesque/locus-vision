<script lang="ts">
	import Icon, { type IconName } from '#lib/components/icon.svelte';
	import { page } from '$app/state';
	import Logo from './logo.svelte';

	const links: { href: string; label: string; icon: IconName }[] = [
		{ href: '/', label: 'Overview', icon: 'house' },
		{ href: '/livestream', label: 'Cameras', icon: 'video' },
		{ href: '/video-analytics', label: 'Videos', icon: 'film' },
		{ href: '/analytics', label: 'Analytics', icon: 'chart-column' },
		{ href: '/system', label: 'System', icon: 'cpu' },
		{ href: '/settings', label: 'Settings', icon: 'settings' }
	];
	const KEY = 'sidebar';

	let open = $state(localStorage.getItem(KEY) !== 'closed');
	let menu = $state<HTMLDialogElement>();
	let menuOpen = $state(false);

	function isCurrent(href: string): boolean {
		const path = page.url.pathname;
		if (path.startsWith('/create/')) {
			return href === (page.params.taskId === 'videos' ? '/video-analytics' : '/livestream');
		}
		return path === href || (href !== '/' && path.startsWith(`${href}/`));
	}

	function toggle() {
		open = !open;
		localStorage.setItem(KEY, open ? 'open' : 'closed');
	}
</script>

{#snippet nav(withText: boolean, desktop = false)}
	<nav aria-label="Main">
		<ul class="grid gap-0.5">
			{#each links as { href, label, icon } (href)}
				<li>
					<a
						{href}
						class={[
							'flex h-11 items-center gap-2.5 rounded-lg px-2.5 transition-colors md:h-9',
							isCurrent(href)
								? 'bg-muted font-medium text-foreground'
								: 'text-muted-foreground hover:bg-muted hover:text-foreground'
						]}
						aria-current={isCurrent(href) ? 'page' : undefined}
						aria-label={withText ? undefined : label}
						title={desktop ? label : undefined}
						onclick={() => menu?.close()}
					>
						<Icon name={icon} />
						{#if withText}<span class={desktop ? 'sr-only lg:not-sr-only' : undefined}>
								{label}
							</span>{/if}
					</a>
				</li>
			{/each}
		</ul>
	</nav>
{/snippet}

<aside
	class={[
		'sticky top-0 hidden h-dvh w-14 shrink-0 flex-col gap-4 border-r bg-surface p-2 md:flex',
		open && 'lg:w-48'
	]}
>
	<div class="mt-1 flex h-9 items-center gap-2.5 px-2.5 font-semibold">
		<Logo class="size-5 shrink-0" />
		{#if open}<span class="hidden lg:inline">Locus</span>{/if}
	</div>
	{@render nav(open, true)}
	<button
		class="btn btn-quiet btn-icon mt-auto hidden lg:inline-flex"
		onclick={toggle}
		aria-expanded={open}
		aria-label={open ? 'Collapse the sidebar' : 'Expand the sidebar'}
		title={open ? 'Collapse' : 'Expand'}
	>
		<Icon name="panel-left" />
	</button>
</aside>

<div class="sticky top-0 z-10 flex h-14 items-center gap-2 border-b bg-surface px-2 md:hidden">
	<button
		class="btn btn-quiet btn-icon"
		aria-label="Open the menu"
		aria-expanded={menuOpen}
		aria-controls="main-menu"
		onclick={() => {
			menu?.showModal();
			menuOpen = true;
		}}
	>
		<Icon name="menu" />
	</button>
	<span class="flex items-center gap-2 font-semibold"><Logo class="size-5" />Locus</span>
</div>

<dialog
	bind:this={menu}
	id="main-menu"
	onclose={() => (menuOpen = false)}
	class="h-dvh max-h-none w-64 border-r bg-surface p-2 text-foreground md:hidden"
	aria-label="Menu"
	onclick={(e) => e.target === menu && menu.close()}
>
	<div class="mb-3 flex h-9 items-center justify-between pl-2.5 font-medium">
		Locus
		<button
			class="btn btn-quiet btn-icon"
			aria-label="Close the menu"
			onclick={() => menu?.close()}
		>
			<Icon name="x" />
		</button>
	</div>
	{@render nav(true)}
</dialog>

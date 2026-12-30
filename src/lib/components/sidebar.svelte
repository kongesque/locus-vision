<script lang="ts">
	import Icon, { type IconName } from '#lib/components/icon.svelte';
	import { cameras } from '#lib/cameras.svelte.ts';
	import { settings } from '#lib/settings.svelte.ts';
	import { page } from '$app/state';
	import Logo from './logo.svelte';

	const links: { href: string; label: string; icon: IconName }[] = [
		{ href: '/livestream', label: 'Cameras', icon: 'video' },
		{ href: '/video-analytics', label: 'Videos', icon: 'film' },
		{ href: '/analytics', label: 'Analytics', icon: 'chart-column' },
		{ href: '/system', label: 'System', icon: 'cpu' }
	];
	const KEY = 'sidebar';

	let open = $state(localStorage.getItem(KEY) !== 'closed');
	let menu = $state<HTMLDialogElement>();
	let menuOpen = $state(false);

	const running = $derived(cameras.list?.filter((c) => c.status !== 'draft') ?? []);

	function isCurrent(href: string): boolean {
		const path = page.url.pathname;
		if (path.startsWith('/create/')) {
			return href === (page.params.taskId === 'videos' ? '/video-analytics' : '/livestream');
		}
		return path === href || path.startsWith(`${href}/`);
	}

	function toggle() {
		open = !open;
		localStorage.setItem(KEY, open ? 'open' : 'closed');
	}
</script>

{#snippet nav(withText: boolean, desktop = false)}
	{const inList = $derived(withText && running.some((c) => c.id === page.params.taskId))}
	<nav class="grid flex-1 grid-cols-1 content-start gap-5 overflow-y-auto px-2" aria-label="Main">
		<ul class="grid grid-cols-1 gap-0.5">
			{#each links as { href, label, icon } (href)}
				<li>
					<a
						{href}
						class={[
							'nav-link',
							isCurrent(href) && 'nav-current',
							isCurrent(href) && inList && 'max-md:bg-transparent lg:bg-transparent'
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
		{#if withText && running.length > 0}
			<section class={desktop ? 'max-lg:hidden' : undefined}>
				<h2 class="note px-3 pb-1.5">Live</h2>
				<ul class="grid grid-cols-1 gap-0.5">
					{#each running as { id, name } (id)}
						{const current = $derived(page.params.taskId === id)}
						<li>
							<a
								href="/livestream/{id}"
								class={['nav-link', current && 'nav-current']}
								aria-current={current ? 'page' : undefined}
								title={name}
								onclick={() => menu?.close()}
							>
								<span class="truncate">{name}</span>
							</a>
						</li>
					{/each}
				</ul>
			</section>
		{/if}
	</nav>
	<div class="p-2">
		<button
			class="nav-link w-full"
			aria-label={withText ? undefined : 'Settings'}
			title={desktop ? 'Settings' : undefined}
			onclick={() => {
				menu?.close();
				settings.tab = 'account';
			}}
		>
			<Icon name="settings" />
			{#if withText}<span class={desktop ? 'sr-only lg:not-sr-only' : undefined}>
					Settings
				</span>{/if}
		</button>
	</div>
{/snippet}

<aside
	class={['sticky top-0 hidden h-dvh w-14 shrink-0 flex-col bg-sidebar md:flex', open && 'lg:w-58']}
>
	<!-- The logo and all icons have the same center line, also when the sidebar is closed. -->
	<div class="flex h-12 shrink-0 items-center justify-between px-2">
		<Logo class={['mx-2 size-6 shrink-0', !open && 'lg:hidden']} />
		<button
			class={[
				'btn btn-quiet btn-icon group max-lg:hidden',
				!open && 'relative w-10! focus-visible:text-foreground'
			]}
			onclick={toggle}
			aria-expanded={open}
			aria-label="Sidebar"
			title={open ? 'Collapse' : 'Expand'}
		>
			{#if open}
				<Icon name="panel-left" />
			{:else}
				<Logo
					class="size-6! text-foreground transition-opacity group-hover:opacity-0 group-focus-visible:opacity-0"
				/>
				<span
					class="absolute inset-0 grid place-items-center opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100"
				>
					<Icon name="panel-left" />
				</span>
			{/if}
		</button>
	</div>
	{@render nav(open, true)}
</aside>

<!-- Lies on the empty left end of the bar of the page. -->
<button
	class="btn btn-quiet btn-icon fixed top-0.5 left-1 z-20 md:hidden"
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

<dialog
	bind:this={menu}
	id="main-menu"
	onclose={() => (menuOpen = false)}
	class="h-dvh max-h-none w-72 max-w-[calc(100%-3rem)] bg-sidebar text-foreground md:hidden"
	aria-label="Menu"
	onclick={(e) => e.target === menu && menu.close()}
>
	<div class="flex h-full flex-col">
		<div class="flex h-12 shrink-0 items-center justify-between px-2">
			<Logo class="mx-2 size-6" />
			<button
				class="btn btn-quiet btn-icon"
				aria-label="Close the menu"
				onclick={() => menu?.close()}
			>
				<Icon name="x" />
			</button>
		</div>
		{@render nav(true)}
	</div>
</dialog>

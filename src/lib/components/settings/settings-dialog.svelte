<script lang="ts">
	import { canEdit } from '#lib/permissions.ts';
	import { settings, type SettingsTab } from '#lib/settings.svelte.ts';
	import type { User } from '#lib/types.ts';
	import Dialog from '../dialog.svelte';
	import Icon from '../icon.svelte';
	import AccountTab from './account-tab.svelte';
	import AdminTab from './admin-tab.svelte';
	import ModelsTab from './models-tab.svelte';

	let { user }: { user: User } = $props();

	const editable = $derived(canEdit(user));
	const tabs = $derived<{ id: SettingsTab; label: string }[]>([
		{ id: 'account', label: 'Account' },
		{ id: 'models', label: 'Models' },
		...(editable ? [{ id: 'admin' as const, label: 'Admin' }] : [])
	]);

	function close() {
		settings.tab = undefined;
	}
</script>

<Dialog
	title="Settings"
	large
	bind:open={
		() => Boolean(settings.tab),
		(open) => {
			if (!open) close();
		}
	}
>
	<div class="flex h-full flex-col bg-background md:flex-row">
		<div
			class="flex shrink-0 flex-col gap-x-2 px-2 pb-1 max-md:border-b max-md:pb-2 md:w-44 md:bg-sidebar"
		>
			<h2 class="flex h-12 items-center px-3 font-semibold">Settings</h2>
			<nav class="flex gap-0.5 md:flex-col" aria-label="Settings">
				{#each tabs as { id, label } (id)}
					<button
						class={['nav-link', settings.tab === id && 'nav-current']}
						aria-current={settings.tab === id ? 'true' : undefined}
						onclick={() => (settings.tab = id)}
					>
						{label}
					</button>
				{/each}
			</nav>
		</div>
		<button
			class="btn btn-quiet btn-icon absolute top-2 right-2 max-md:top-0.5"
			aria-label="Close"
			title="Close"
			onclick={close}
		>
			<Icon name="x" />
		</button>
		<div
			class="flex-1 overflow-y-auto px-5 pb-4 max-md:pt-1 md:mt-12 md:[scrollbar-gutter:stable] md:pr-4 md:pl-6"
		>
			{#if settings.tab === 'models'}
				<ModelsTab {editable} />
			{:else if settings.tab === 'admin'}
				<AdminTab userId={user.id} />
			{:else}
				<AccountTab {user} />
			{/if}
		</div>
	</div>
</Dialog>

<script lang="ts">
	import { page } from '$app/state';
	import Page from '#lib/components/page.svelte';
	import AccountTab from '#lib/components/settings/account-tab.svelte';
	import AdminTab from '#lib/components/settings/admin-tab.svelte';
	import ModelsTab from '#lib/components/settings/models-tab.svelte';
	import { canEdit } from '#lib/permissions.ts';

	let { data } = $props();

	const editable = $derived(canEdit(data.user));
	const tabs = $derived([
		{ id: 'account', label: 'Account' },
		{ id: 'models', label: 'Models' },
		...(editable ? [{ id: 'admin', label: 'Administration' }] : [])
	]);
	const current = $derived(
		tabs.find((tab) => tab.id === page.url.searchParams.get('tab'))?.id ?? 'account'
	);
</script>

<Page title="Settings">
	<nav class="-mt-4 flex max-w-2xl flex-wrap gap-x-5 border-b" aria-label="Settings">
		{#each tabs as tab (tab.id)}
			<a
				href="?tab={tab.id}"
				class={[
					'-mb-px inline-flex min-h-11 items-center border-b transition-colors',
					tab.id === current
						? 'border-foreground font-semibold'
						: 'border-transparent text-muted-foreground hover:text-foreground'
				]}
				aria-current={tab.id === current ? 'page' : undefined}
			>
				{tab.label}
			</a>
		{/each}
	</nav>

	<div class="grid max-w-2xl gap-6">
		{#if current === 'models'}
			<ModelsTab {editable} />
		{:else if current === 'admin'}
			{#if data.admin}<AdminTab {...data.admin} userId={data.user.id} />{/if}
		{:else}
			<AccountTab user={data.user} />
		{/if}
	</div>
</Page>

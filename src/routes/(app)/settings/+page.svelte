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
		...(editable ? [{ id: 'admin', label: 'Admin' }] : [])
	]);
	const current = $derived(
		tabs.find((tab) => tab.id === page.url.searchParams.get('tab'))?.id ?? 'account'
	);
</script>

<Page title="Settings">
	{#snippet actions()}
		<nav class="-mr-2 flex" aria-label="Settings">
			{#each tabs as tab (tab.id)}
				<a
					href="?tab={tab.id}"
					class={['btn btn-quiet', tab.id === current && 'text-foreground!']}
					aria-current={tab.id === current ? 'page' : undefined}
				>
					{tab.label}
				</a>
			{/each}
		</nav>
	{/snippet}

	<div class="mx-auto grid w-full max-w-xl gap-12 md:py-7">
		{#if current === 'models'}
			<ModelsTab {editable} />
		{:else if current === 'admin'}
			{#if data.admin}<AdminTab {...data.admin} userId={data.user.id} />{/if}
		{:else}
			<AccountTab user={data.user} />
		{/if}
	</div>
</Page>

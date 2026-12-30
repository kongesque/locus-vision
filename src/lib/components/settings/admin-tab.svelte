<script lang="ts">
	import { goto } from '$app/navigation';
	import { Action } from '#lib/action.svelte.ts';
	import { api, errorMessage } from '#lib/api.ts';
	import { refreshCameras } from '#lib/cameras.svelte.ts';
	import { Models } from '#lib/models.svelte.ts';
	import type { Account, AppSettings } from '#lib/types.ts';
	import ConfirmDialog from '../confirm-dialog.svelte';
	import Icon from '../icon.svelte';

	/** The signed-in user cannot change their own row. */
	let { userId }: { userId: number } = $props();

	let users = $state.raw<Account[]>([]);
	let settings = $state.raw<AppSettings>();
	let error = $state('');

	const models = new Models();
	const action = new Action();
	const test = new Action();
	let selected = $state.raw<Account>();
	let deletingUser = $state(false);
	let deletingMedia = $state(false);

	const choices = $derived(
		models.list.filter((m) => m.installed || m.name === settings?.default_model)
	);

	async function load() {
		try {
			[users, settings] = await Promise.all([
				api<Account[]>('/api/admin/users'),
				api<AppSettings>('/api/admin/app-settings')
			]);
		} catch (e) {
			error = errorMessage(e);
		}
	}
	load();

	/** Loads the values again after an error too, so that the controls show what is saved. */
	async function send(path: string, json: unknown) {
		await action.run(() => api(path, { method: 'PUT', json }));
		await load();
	}
</script>

{#if error || action.error}
	<p class="notice notice-danger" role="alert">{error || action.error}</p>
{/if}
{#if settings}
	<div class="settings">
		<label class="setting">
			<span class="min-w-0 flex-1">
				Open sign-up
				<span class="note">Everyone who can open this page may create a viewer account.</span>
			</span>
			<input
				class="switch"
				type="checkbox"
				role="switch"
				checked={settings.allow_signup}
				disabled={action.busy}
				onchange={(e) => send('/api/admin/app-settings', { allow_signup: e.currentTarget.checked })}
			/>
		</label>
		{#if choices.length > 0}
			<label class="setting">
				Default model
				<select
					class="input"
					value={settings.default_model}
					disabled={action.busy}
					onchange={(e) =>
						send('/api/admin/app-settings', { default_model: e.currentTarget.value })}
				>
					{#each choices as model (model.name)}
						<option value={model.name}>
							{model.label}{model.installed ? '' : ' (not installed)'}
						</option>
					{/each}
				</select>
			</label>
		{/if}
		<div class="setting">
			<label class="min-w-0 flex-1" for="webhook">
				Webhook
				<span class="note">
					{#if test.error}
						<span class="text-danger">{test.error}</span>
					{:else if test.done}
						The test message was sent.
					{:else}
						This address gets a message when a zone is over its limit.
					{/if}
				</span>
			</label>
			<div class="flex w-64 items-center gap-2 max-sm:w-full">
				<input
					id="webhook"
					class="input flex-1"
					type="url"
					placeholder="https://"
					value={settings.webhook_url}
					disabled={action.busy}
					onchange={(e) => {
						test.reset();
						send('/api/admin/app-settings', { webhook_url: e.currentTarget.value });
					}}
				/>
				{#if settings.webhook_url}
					<button
						class="btn"
						disabled={test.busy || action.busy}
						onclick={() => test.run(() => api('/api/admin/webhook/test', { method: 'POST' }))}
					>
						Send test
					</button>
				{/if}
			</div>
		</div>
		{#each users as user (user.id)}
			{const isSelf = $derived(user.id === userId)}
			<div class="setting flex-nowrap!">
				<div class="min-w-0 flex-1 wrap-anywhere">
					{user.name}{isSelf ? ' (you)' : ''}
					<span class="note">{user.email}</span>
				</div>
				<div class="flex shrink-0 items-center gap-2">
					<select
						class="input w-28!"
						aria-label="Access of {user.name}"
						title="Viewers can see everything, but only admins can change it."
						value={user.is_active ? user.role : 'blocked'}
						disabled={isSelf || action.busy}
						onchange={(e) => {
							const role = e.currentTarget.value;
							send(
								`/api/admin/users/${user.id}`,
								role === 'blocked' ? { is_active: false } : { is_active: true, role }
							);
						}}
					>
						<option value="admin">Admin</option>
						<option value="viewer">Viewer</option>
						<option value="blocked">Blocked</option>
					</select>
					{#if isSelf}
						<span class="w-11 shrink-0 md:w-8" aria-hidden="true"></span>
					{:else}
						<button
							class="btn btn-icon"
							aria-label="Delete {user.name}"
							title="Delete"
							onclick={() => {
								selected = user;
								deletingUser = true;
							}}
						>
							<Icon name="x" />
						</button>
					{/if}
				</div>
			</div>
		{/each}
		<div class="setting">
			<div class="min-w-0 flex-1">
				Delete all cameras and videos
				<span class="note">Users and models stay.</span>
			</div>
			<button class="btn text-danger!" onclick={() => (deletingMedia = true)}>Delete</button>
		</div>
	</div>
{:else if !error}
	<p class="py-4 text-muted-foreground">Loading</p>
{/if}

<ConfirmDialog
	bind:open={deletingUser}
	title="Delete user"
	text={`The account of ${selected?.name} will be deleted. This cannot be undone.`}
	button="Delete user"
	onconfirm={async () => {
		await api(`/api/admin/users/${selected!.id}`, { method: 'DELETE' });
		await load();
	}}
/>
<ConfirmDialog
	bind:open={deletingMedia}
	title="Delete all cameras and videos"
	text="All cameras, videos and results will be deleted. This cannot be undone."
	button="Delete everything"
	word="DELETE"
	onconfirm={async () => {
		await api('/api/admin/media', { method: 'DELETE' });
		refreshCameras();
		await goto('/livestream');
	}}
/>

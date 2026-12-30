<script lang="ts">
	import { goto } from '$app/navigation';
	import { Action } from '#lib/action.svelte.ts';
	import { api, errorMessage } from '#lib/api.ts';
	import { refreshCameras } from '#lib/cameras.svelte.ts';
	import { Models } from '#lib/models.svelte.ts';
	import type { Account, AppSettings } from '#lib/types.ts';
	import ConfirmDialog from '../confirm-dialog.svelte';
	import FormResult from '../form-result.svelte';

	/** The signed-in user cannot change their own row. */
	let { userId }: { userId: number } = $props();

	let users = $state.raw<Account[]>([]);
	let settings = $state.raw<AppSettings>();
	let error = $state('');

	const models = new Models();
	const appAction = new Action();
	const userAction = new Action();
	const mediaAction = new Action();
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
	async function send(action: Action, path: string, json: unknown) {
		await action.run(() => api(path, { method: 'PUT', json }));
		await load();
	}
</script>

{#if error}
	<p class="notice notice-danger" role="alert">{error}</p>
{:else if !settings}
	<p class="text-muted-foreground">Loading</p>
{:else}
	<section class="grid gap-4">
		<h2 class="section-title">General</h2>
		<label class="check">
			<input
				type="checkbox"
				checked={settings.allow_signup}
				disabled={appAction.busy}
				onchange={(e) =>
					send(appAction, '/api/admin/app-settings', { allow_signup: e.currentTarget.checked })}
			/>
			Everyone who can open this page may create a viewer account
		</label>
		{#if choices.length > 0}
			<label class="field max-w-xs">
				Default model
				<select
					class="input"
					value={settings.default_model}
					disabled={appAction.busy}
					onchange={(e) =>
						send(appAction, '/api/admin/app-settings', { default_model: e.currentTarget.value })}
				>
					{#each choices as model (model.name)}
						<option value={model.name}>
							{model.label}{model.installed ? '' : ' (not installed)'}
						</option>
					{/each}
				</select>
			</label>
		{/if}
		<FormResult action={appAction} />
	</section>

	<section class="grid gap-2">
		<h2 class="section-title">Users</h2>
		<p class="text-muted-foreground">Viewers can see everything, but only admins can change it.</p>
		{#if userAction.error}
			<p class="notice notice-danger" role="alert">{userAction.error}</p>
		{/if}
		<table class="table max-sm:[&_td]:px-1.5 max-sm:[&_th]:px-1.5">
			<thead>
				<tr>
					<th>User</th>
					<th>Role</th>
					<th>Active</th>
					<th><span class="sr-only">Actions</span></th>
				</tr>
			</thead>
			<tbody>
				{#each users as user (user.id)}
					{const isSelf = $derived(user.id === userId)}
					<tr>
						<td class="wrap-anywhere">
							{user.name}{isSelf ? ' (you)' : ''}
							<span class="note block">{user.email}</span>
						</td>
						<td>
							<select
								class="input h-8 w-auto"
								aria-label="Role of {user.name}"
								value={user.role}
								disabled={isSelf || userAction.busy}
								onchange={(e) =>
									send(userAction, `/api/admin/users/${user.id}`, {
										role: e.currentTarget.value
									})}
							>
								<option value="admin">Admin</option>
								<option value="viewer">Viewer</option>
							</select>
						</td>
						<td>
							<input
								type="checkbox"
								aria-label="{user.name} is active"
								checked={user.is_active}
								disabled={isSelf || userAction.busy}
								onchange={() =>
									send(userAction, `/api/admin/users/${user.id}`, { is_active: !user.is_active })}
							/>
						</td>
						<td class="number">
							{#if !isSelf}
								<button
									class="btn btn-quiet px-0 sm:-mr-2 sm:px-2"
									aria-label="Delete {user.name}"
									onclick={() => {
										selected = user;
										deletingUser = true;
									}}
								>
									Delete
								</button>
							{/if}
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</section>

	<section class="grid gap-3">
		<h2 class="section-title">Cameras and videos</h2>
		<p class="text-muted-foreground">
			Delete all cameras, videos and their results. Users and models stay.
		</p>
		<FormResult action={mediaAction} done="All cameras and videos were deleted" />
		<button class="btn justify-self-start text-danger" onclick={() => (deletingMedia = true)}>
			Delete all cameras and videos
		</button>
	</section>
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
		mediaAction.done = true;
	}}
/>

<script lang="ts">
	import { refreshAll } from '$app/navigation';
	import { Action } from '#lib/action.svelte.ts';
	import { api, ApiError } from '#lib/api.ts';
	import { getTheme, setTheme, type Theme } from '#lib/theme.ts';
	import type { User } from '#lib/types.ts';
	import { untrack } from 'svelte';
	import ConfirmDialog from '../confirm-dialog.svelte';

	let { user }: { user: User } = $props();

	const THEMES: { value: Theme; label: string }[] = [
		{ value: 'dark', label: 'Dark' },
		{ value: 'light', label: 'Light' },
		{ value: 'system', label: 'Device' }
	];

	const profile = new Action();
	const password = new Action();
	const session = new Action();
	let name = $state(untrack(() => user.name));
	let email = $state(untrack(() => user.email));
	const isChanged = $derived(name !== user.name || email !== user.email);
	let currentPassword = $state('');
	let newPassword = $state('');
	let repeatedPassword = $state('');
	let changingPassword = $state(false);
	let theme = $state(getTheme());
	let signingOut = $state(false);
	let deleting = $state(false);

	function saveProfile(e: SubmitEvent) {
		e.preventDefault();
		profile.run(async () => {
			await api('/api/settings/account', { method: 'PUT', json: { name, email } });
			await refreshAll();
		});
	}

	/** Loads the app again, so nothing of this account stays in memory. */
	function leave() {
		window.location.assign('/login');
	}

	function signOut() {
		session.run(async () => {
			await api('/api/auth/logout', { method: 'POST' });
			leave();
		});
	}

	function changePassword(e: SubmitEvent) {
		e.preventDefault();
		password.run(async () => {
			if (newPassword !== repeatedPassword) throw new ApiError('The new passwords are different.');
			await api('/api/settings/password', {
				method: 'PUT',
				json: { current_password: currentPassword, new_password: newPassword }
			});
			leave();
		});
	}
</script>

<div class="settings">
	<form onsubmit={saveProfile}>
		<label class="setting">
			Name
			<input class="input" bind:value={name} autocomplete="name" required />
		</label>
		<label class="setting">
			Email
			<input class="input" type="email" bind:value={email} autocomplete="email" required />
		</label>
		{#if isChanged}
			<div class="setting">
				<p class="text-danger" role="alert">{profile.error}</p>
				<button class="btn btn-primary" disabled={profile.busy}>Save</button>
			</div>
		{/if}
	</form>

	<div class="setting">
		Theme
		<div class="segments" role="radiogroup" aria-label="Theme">
			{#each THEMES as { value, label } (value)}
				<label>
					<input
						type="radio"
						name="theme"
						{value}
						bind:group={theme}
						onchange={() => setTheme(value)}
					/>
					{label}
				</label>
			{/each}
		</div>
	</div>

	{#if changingPassword}
		<form onsubmit={changePassword}>
			<input class="hidden" autocomplete="username" value={user.email} readonly tabindex="-1" />
			<label class="setting">
				Current password
				<input
					class="input"
					type="password"
					bind:value={currentPassword}
					autocomplete="current-password"
					required
				/>
			</label>
			<label class="setting">
				New password
				<input
					class="input"
					type="password"
					bind:value={newPassword}
					autocomplete="new-password"
					minlength="8"
					required
				/>
			</label>
			<label class="setting">
				Repeat the new password
				<input
					class="input"
					type="password"
					bind:value={repeatedPassword}
					autocomplete="new-password"
					required
				/>
			</label>
			<div class="setting">
				{#if password.error}
					<p class="text-danger" role="alert">{password.error}</p>
				{:else}
					<p class="note">You will be signed out on all devices.</p>
				{/if}
				<div class="flex gap-2">
					<button type="button" class="btn" onclick={() => (changingPassword = false)}>
						Cancel
					</button>
					<button class="btn btn-primary" disabled={password.busy}>Change password</button>
				</div>
			</div>
		</form>
	{:else}
		<div class="setting">
			Password
			<button class="btn" onclick={() => (changingPassword = true)}>Change</button>
		</div>

		<div class="setting">
			<div>
				Sign out
				{#if session.error}<p class="text-danger" role="alert">{session.error}</p>{/if}
			</div>
			<div class="flex gap-2">
				<button class="btn" disabled={session.busy} onclick={signOut}>This device</button>
				<button class="btn" onclick={() => (signingOut = true)}>All devices</button>
			</div>
		</div>
		<div class="setting">
			<div>Delete account <span class="note">Cameras, videos and results stay.</span></div>
			<button class="btn text-danger!" onclick={() => (deleting = true)}>Delete</button>
		</div>
	{/if}
</div>

<ConfirmDialog
	bind:open={signingOut}
	title="Sign out everywhere"
	text="You will be signed out on this and all other devices."
	button="Sign out everywhere"
	onconfirm={async () => {
		await api('/api/settings/sessions', { method: 'DELETE' });
		leave();
	}}
/>
<ConfirmDialog
	bind:open={deleting}
	title="Delete account"
	text="Your account will be deleted. Cameras, videos and results stay. This cannot be undone."
	button="Delete account"
	word="DELETE"
	onconfirm={async () => {
		await api('/api/settings/account', { method: 'DELETE' });
		leave();
	}}
/>

<script lang="ts">
	import { refreshAll } from '$app/navigation';
	import { Action } from '#lib/action.svelte.ts';
	import { api, ApiError } from '#lib/api.ts';
	import { getTheme, setTheme, type Theme } from '#lib/theme.ts';
	import type { User } from '#lib/types.ts';
	import { untrack } from 'svelte';
	import ConfirmDialog from '../confirm-dialog.svelte';
	import FormResult from '../form-result.svelte';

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
	let currentPassword = $state('');
	let newPassword = $state('');
	let repeatedPassword = $state('');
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

<form class="grid gap-4 border-b pb-6" onsubmit={saveProfile}>
	<h2 class="section-title">Profile</h2>
	<div class="grid gap-4 sm:grid-cols-2">
		<label class="field">
			Name
			<input class="input" bind:value={name} autocomplete="name" required />
		</label>
		<label class="field">
			Email
			<input class="input" type="email" bind:value={email} autocomplete="email" required />
		</label>
	</div>
	<FormResult action={profile} />
	<button class="btn justify-self-start" disabled={profile.busy}>Save profile</button>
</form>

<section class="row border-b pb-6">
	<h2 class="section-title">Theme</h2>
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
</section>

<form class="grid gap-4 border-b pb-6" onsubmit={changePassword}>
	<h2 class="section-title">Password</h2>
	<input class="hidden" autocomplete="username" value={user.email} readonly tabindex="-1" />
	<label class="field">
		Current password
		<input
			class="input"
			type="password"
			bind:value={currentPassword}
			autocomplete="current-password"
			required
		/>
	</label>
	<div class="grid gap-4 sm:grid-cols-2">
		<label class="field">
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
		<label class="field">
			Repeat the new password
			<input
				class="input"
				type="password"
				bind:value={repeatedPassword}
				autocomplete="new-password"
				required
			/>
		</label>
	</div>
	<p class="note">You will be signed out on all devices.</p>
	{#if password.error}
		<p class="notice notice-danger" role="alert">{password.error}</p>
	{/if}
	<button class="btn justify-self-start" disabled={password.busy}>Change password</button>
</form>

<section class="grid gap-3">
	<h2 class="section-title">Session</h2>
	{#if session.error}<p class="notice notice-danger" role="alert">{session.error}</p>{/if}
	<div class="flex flex-wrap gap-2">
		<button class="btn" disabled={session.busy} onclick={signOut}>Sign out</button>
		<button class="btn" onclick={() => (signingOut = true)}>Sign out everywhere</button>
		<button class="btn text-danger" onclick={() => (deleting = true)}>Delete account</button>
	</div>
</section>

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

<script lang="ts">
	import { invalidateAll } from '$app/navigation';
	import { Action } from '$lib/action.svelte';
	import { api, ApiError } from '$lib/api';
	import { getTheme, setTheme, type Theme } from '$lib/theme';
	import type { User } from '$lib/types';
	import { onMount, untrack } from 'svelte';
	import ConfirmDialog from '../confirm-dialog.svelte';
	import FormResult from '../form-result.svelte';

	let { user }: { user: User } = $props();

	const THEMES: { value: Theme; label: string }[] = [
		{ value: 'system', label: 'Same as device' },
		{ value: 'light', label: 'Light' },
		{ value: 'dark', label: 'Dark' }
	];

	const profile = new Action();
	const password = new Action();
	let name = $state(untrack(() => user.name));
	let email = $state(untrack(() => user.email));
	let currentPassword = $state('');
	let newPassword = $state('');
	let repeatedPassword = $state('');
	let theme = $state<Theme>();
	let signingOut = $state(false);
	let deleting = $state(false);

	onMount(() => {
		theme = getTheme();
	});

	function saveProfile(e: SubmitEvent) {
		e.preventDefault();
		profile.run(async () => {
			await api('/api/settings/account', { method: 'PUT', json: { name, email } });
			await invalidateAll();
		});
	}

	/** The sessions are gone, so go through the sign-out route to clear the cookie too. */
	async function leave() {
		await fetch('/logout', { method: 'POST' });
		window.location.assign('/login');
	}

	function changePassword(e: SubmitEvent) {
		e.preventDefault();
		password.run(async () => {
			if (newPassword !== repeatedPassword) throw new ApiError('The new passwords are different.');
			await api('/api/settings/password', {
				method: 'PUT',
				json: { current_password: currentPassword, new_password: newPassword },
				checksPassword: true
			});
			await leave();
		});
	}
</script>

<form class="card grid gap-4" onsubmit={saveProfile}>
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
	<button class="btn justify-self-start" disabled={profile.busy}>Save</button>
</form>

<fieldset class="card">
	<legend class="section-title float-left mb-3">Colours</legend>
	<div class="clear-both flex flex-wrap gap-x-6 gap-y-2">
		{#each THEMES as { value, label } (value)}
			<label class="check">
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
</fieldset>

<form class="card grid gap-4" onsubmit={changePassword}>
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

<section class="card grid gap-3">
	<h2 class="section-title">Session</h2>
	<div class="flex flex-wrap gap-2">
		<form method="POST" action="/logout"><button class="btn">Sign out</button></form>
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
		await leave();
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
		await leave();
	}}
/>

<script lang="ts">
	import { goto } from '$app/navigation';
	import { Action } from '#lib/action.svelte.ts';
	import { api } from '#lib/api.ts';
	import type { Snippet } from 'svelte';
	import Logo from './logo.svelte';

	interface Props {
		title: string;
		button: string;
		/** Creates the account first. */
		isNew?: boolean;
		note?: string;
		footer?: Snippet;
	}

	let { title, button, isNew = false, note, footer }: Props = $props();

	const action = new Action();
	let name = $state('');
	let email = $state('');
	let password = $state('');
	let showPassword = $state(false);
	/** Signing in can fail after the account was created. */
	let created = $state(false);

	function submit(e: SubmitEvent) {
		e.preventDefault();
		action.run(async () => {
			if (isNew && !created) {
				await api('/api/auth/register', { method: 'POST', json: { name, email, password } });
				created = true;
			}
			await api('/api/auth/login', { method: 'POST', json: { email, password }, stayOn401: true });
			await goto('/');
		});
	}
</script>

<svelte:head>
	<title>{title} · Locus</title>
</svelte:head>

<main class="mx-auto flex min-h-svh max-w-sm flex-col justify-center gap-6 px-6 py-16">
	<span class="absolute top-[18px] left-[18px] flex items-center gap-2.5 font-semibold">
		<Logo class="size-5" />Locus
	</span>
	<div>
		<h1 class="page-title">{title}</h1>
		{#if note}<p class="mt-1 text-muted-foreground">{note}</p>{/if}
	</div>

	<form class="grid gap-4" onsubmit={submit}>
		{#if action.error}<p class="notice notice-danger" role="alert">{action.error}</p>{/if}
		{#if isNew}
			<label class="field">
				Name
				<input class="input h-10!" bind:value={name} autocomplete="name" required />
			</label>
		{/if}
		<label class="field">
			Email
			<input class="input h-10!" type="email" bind:value={email} autocomplete="username" required />
		</label>
		<label class="field">
			Password
			<input
				class="input h-10!"
				type={showPassword ? 'text' : 'password'}
				bind:value={password}
				autocomplete={isNew ? 'new-password' : 'current-password'}
				minlength={isNew ? 8 : undefined}
				aria-describedby={isNew ? 'password-note' : undefined}
				required
			/>
		</label>
		{#if isNew}<p id="password-note" class="note -mt-2">At least 8 characters</p>{/if}
		<label class="check">
			<input type="checkbox" bind:checked={showPassword} />
			Show password
		</label>
		<button class="btn btn-primary h-10!" disabled={action.busy}>
			{action.busy ? (isNew && !created ? 'Creating account…' : 'Signing in…') : button}
		</button>
	</form>

	{@render footer?.()}
</main>

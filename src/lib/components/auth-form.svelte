<script lang="ts">
	import { enhance } from '$app/forms';
	import type { Snippet } from 'svelte';
	import Logo from './logo.svelte';

	interface Props {
		title: string;
		button: string;
		form: { error?: string; name?: string; email?: string } | null;
		/** Ask for a name, and for a password that is new. */
		isNew?: boolean;
		note?: string;
		footer?: Snippet;
	}

	let { title, button, form, isNew = false, note, footer }: Props = $props();
	let showPassword = $state(false);
	let busy = $state(false);
</script>

<svelte:head>
	<title>{title} · Locus</title>
</svelte:head>

<main class="mx-auto flex min-h-svh max-w-sm flex-col justify-center gap-6 p-6">
	<Logo class="size-8" />
	<div>
		<h1 class="page-title">{title}</h1>
		{#if note}<p class="mt-1 text-muted-foreground">{note}</p>{/if}
	</div>

	<form
		method="POST"
		class="grid gap-4"
		use:enhance={() => {
			busy = true;
			return async ({ update }) => {
				await update({ reset: false });
				busy = false;
			};
		}}
	>
		{#if form?.error}<p class="notice notice-danger" role="alert">{form.error}</p>{/if}
		{#if isNew}
			<label class="field">
				Name
				<input class="input" name="name" autocomplete="name" value={form?.name ?? ''} required />
			</label>
		{/if}
		<label class="field">
			Email
			<input
				class="input"
				name="email"
				type="email"
				autocomplete="username"
				value={form?.email ?? ''}
				required
			/>
		</label>
		<label class="field">
			Password
			<input
				class="input"
				name="password"
				type={showPassword ? 'text' : 'password'}
				autocomplete={isNew ? 'new-password' : 'current-password'}
				minlength={isNew ? 8 : undefined}
				required
			/>
			{#if isNew}<span class="note">At least 8 characters</span>{/if}
		</label>
		<label class="check">
			<input type="checkbox" bind:checked={showPassword} />
			Show password
		</label>
		<button class="btn btn-primary" disabled={busy}>{button}</button>
	</form>

	{@render footer?.()}
</main>

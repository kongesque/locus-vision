<script lang="ts">
	import { Action } from '#lib/action.svelte.ts';
	import Dialog from './dialog.svelte';

	interface Props {
		open: boolean;
		title: string;
		/** What will happen */
		text: string;
		button: string;
		/** The user has to type this word first. */
		word?: string;
		onconfirm: () => Promise<unknown>;
	}

	let { open = $bindable(), title, text, button, word, onconfirm }: Props = $props();
	const action = new Action();
	let typed = $state('');

	$effect(() => {
		if (open) return;
		action.reset();
		typed = '';
	});

	async function submit(e: SubmitEvent) {
		e.preventDefault();
		if (await action.run(onconfirm)) open = false;
	}
</script>

<Dialog bind:open {title}>
	<form class="grid gap-4" onsubmit={submit}>
		<p class="wrap-anywhere">{text}</p>
		{#if word}
			<label class="field">
				Type {word} to confirm
				<input class="input" bind:value={typed} autocomplete="off" />
			</label>
		{/if}
		{#if action.error}<p class="notice notice-danger" role="alert">{action.error}</p>{/if}
		<div class="flex justify-end gap-2">
			<button type="button" class="btn" onclick={() => (open = false)}>Cancel</button>
			<button class="btn btn-danger" disabled={action.busy || (!!word && typed !== word)}>
				{button}
			</button>
		</div>
	</form>
</Dialog>

<script lang="ts">
	import { Action } from '#lib/action.svelte.ts';
	import Dialog from './dialog.svelte';

	interface Props {
		open: boolean;
		name: string;
		onrename: (name: string) => Promise<unknown>;
	}

	let { open = $bindable(), name, onrename }: Props = $props();
	const action = new Action();
	let value = $state('');

	$effect(() => {
		if (!open) return;
		value = name;
		action.reset();
	});

	async function submit(e: SubmitEvent) {
		e.preventDefault();
		if (await action.run(() => onrename(value.trim()))) open = false;
	}
</script>

<Dialog bind:open title="Rename">
	<form class="grid gap-4" onsubmit={submit}>
		<label class="field">
			Name
			<input class="input" bind:value required maxlength="100" />
		</label>
		{#if action.error}<p class="notice notice-danger" role="alert">{action.error}</p>{/if}
		<div class="flex justify-end gap-2">
			<button type="button" class="btn" onclick={() => (open = false)}>Cancel</button>
			<button class="btn btn-primary" disabled={action.busy || !value.trim()}>Save</button>
		</div>
	</form>
</Dialog>

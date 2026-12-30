<script lang="ts">
	import AuthForm from '$lib/components/auth-form.svelte';

	let { form } = $props();
</script>

<AuthForm title="Create an account" button="Sign up" isNew {form}>
	{#snippet footer()}
		<p class="text-muted-foreground">
			Already have an account? <a class="link" href="/login">Sign in</a>
		</p>
	{/snippet}
</AuthForm>

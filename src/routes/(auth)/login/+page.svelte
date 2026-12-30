<script lang="ts">
	import AuthForm from '$lib/components/auth-form.svelte';

	let { form, data } = $props();
</script>

<AuthForm title="Sign in to Locus" button="Sign in" {form}>
	{#snippet footer()}
		{#if data.allowSignup}
			<p class="text-muted-foreground">
				No account yet? <a class="link" href="/signup">Sign up</a>
			</p>
		{/if}
	{/snippet}
</AuthForm>

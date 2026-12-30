<script lang="ts">
	import AuthForm from '#lib/components/auth-form.svelte';

	let { data } = $props();
</script>

<AuthForm title="Sign in to Locus" button="Sign in">
	{#snippet footer()}
		{#if data.allowSignup}
			<p class="text-muted-foreground">
				No account yet? <a class="link" href="/signup">Sign up</a>
			</p>
		{/if}
	{/snippet}
</AuthForm>

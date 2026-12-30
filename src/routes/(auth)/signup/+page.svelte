<script lang="ts">
	import AuthForm from '#lib/components/auth-form.svelte';
</script>

<AuthForm title="Create an account" button="Sign up" isNew>
	{#snippet footer()}
		<p class="text-muted-foreground">
			Already have an account? <a class="link" href="/login">Sign in</a>
		</p>
	{/snippet}
</AuthForm>

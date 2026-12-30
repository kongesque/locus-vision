<script lang="ts">
	import AuthForm from '$lib/components/auth-form.svelte';

	let { form } = $props();
</script>

<AuthForm
	title="Set up Locus"
	note="Create the admin account. Videos and results stay on this computer."
	button="Create account"
	isNew
	{form}
/>

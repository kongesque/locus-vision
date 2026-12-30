<script lang="ts">
	import type { Snippet } from 'svelte';

	interface Props {
		kind: 'success' | 'warning' | 'danger' | 'neutral';
		children: Snippet;
	}

	let { kind, children }: Props = $props();

	const COLORS = {
		success: 'bg-success',
		warning: 'bg-warning',
		danger: 'bg-danger',
		neutral: 'bg-muted-foreground'
	};
</script>

<span class="inline-flex items-center gap-1.5 text-xs whitespace-nowrap text-muted-foreground">
	<span class={['size-1.5 rounded-full', COLORS[kind]]}></span>
	{@render children()}
</span>

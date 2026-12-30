<script lang="ts">
	import type { Snippet } from 'svelte';
	import Icon from './icon.svelte';

	/** Links and buttons for what is not needed often */
	let { children }: { children: Snippet } = $props();

	let menu = $state<HTMLElement>();
</script>

<button class="btn btn-quiet btn-icon" popovertarget="more" aria-label="More" title="More">
	<Icon name="ellipsis" />
</button>
<!-- Closes before the button does its work, so that the focus returns here after a dialog. -->
<div
	bind:this={menu}
	id="more"
	popover
	class="menu"
	onclickcapture={(e) => e.target !== menu && menu?.hidePopover()}
>
	{@render children()}
</div>

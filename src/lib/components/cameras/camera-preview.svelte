<script lang="ts">
	import { Live } from '#lib/live.svelte.ts';
	import LivePicture from './live-picture.svelte';

	interface Props {
		/** API path of the preview */
		path: string;
		alt: string;
		/** Connect again after an error */
		retry?: boolean;
		/** Size of the picture, 0 until it is known */
		width?: number;
		height?: number;
	}

	let { path, alt, retry = true, width = $bindable(0), height = $bindable(0) }: Props = $props();

	const live = new Live(() => path, { retry: () => retry });
</script>

<LivePicture {live} {alt} bind:width bind:height />

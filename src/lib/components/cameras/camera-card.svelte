<script lang="ts">
	import { Live } from '#lib/live.svelte.ts';
	import type { Camera } from '#lib/types.ts';
	import LivePicture from './live-picture.svelte';

	let { camera }: { camera: Camera } = $props();

	let tile = $state<HTMLElement>();
	let visible = $state(false);

	const live = new Live(() => `/api/livestream/${camera.id}`, {
		small: true,
		showPicture: () => visible
	});

	$effect(() => {
		const observer = new IntersectionObserver(([entry]) => (visible = entry.isIntersecting));
		observer.observe(tile!);
		return () => observer.disconnect();
	});
</script>

<a
	bind:this={tile}
	href="/livestream/{camera.id}"
	class="group grid min-w-0 overflow-hidden rounded-xl border bg-surface transition-colors hover:border-input"
>
	<div class="relative aspect-video bg-black text-neutral-400">
		<LivePicture {live} alt="" />
	</div>
	<div class="flex items-baseline justify-between gap-3 border-t px-4 py-2.5">
		<span class="min-w-0 font-medium wrap-anywhere">
			<span
				class={[
					'mr-1.5 inline-block size-1.5 rounded-full align-middle',
					{ live: 'bg-success', connecting: 'bg-warning', offline: 'bg-danger' }[live.state]
				]}
			></span>
			{camera.name}
		</span>
		{#if live.total !== undefined}
			<span class="text-muted-foreground" title="Since the camera was started">
				<span class="font-semibold text-foreground">{live.total.toLocaleString()}</span> counted
			</span>
		{/if}
	</div>
</a>

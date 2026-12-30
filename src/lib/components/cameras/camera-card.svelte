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
	class="group grid min-w-0 overflow-hidden rounded-lg border bg-surface hover:border-input"
>
	<div class="relative aspect-video bg-black text-neutral-400">
		<LivePicture {live} alt="" zones={camera.zones} small />
	</div>
	<div class="flex items-baseline justify-between gap-2 border-t px-3 py-2.5">
		<span class="min-w-0 truncate font-medium" title={camera.name}>
			<span
				class={[
					'mr-1.5 inline-block size-1.5 rounded-full align-middle',
					{ live: 'bg-success', connecting: 'bg-warning', offline: 'bg-danger' }[live.state]
				]}
			></span>
			{camera.name}
		</span>
		<span
			class="text-right text-muted-foreground max-md:min-w-28"
			title="Since the camera was started"
		>
			<span class="font-semibold text-foreground">{live.total?.toLocaleString() ?? '—'}</span> counted
		</span>
	</div>
</a>

<script lang="ts">
	import { Live } from '#lib/live.svelte.ts';
	import type { Camera } from '#lib/types.ts';
	import { countsOf } from '#lib/zones.ts';
	import ZoneCounts from '../zone-counts.svelte';
	import LivePicture from './live-picture.svelte';

	/** `alone`: the only camera, so its picture is large. */
	let { camera, alone }: { camera: Camera; alone: boolean } = $props();

	let tile = $state<HTMLElement>();
	let visible = $state(false);

	const live = new Live(() => `/api/livestream/${camera.id}`, {
		get small() {
			return !alone;
		},
		showPicture: () => visible
	});

	/** Where there is no room for all counts */
	const first = $derived(countsOf(camera.zones)[0]);

	$effect(() => {
		const observer = new IntersectionObserver(([entry]) => (visible = entry.isIntersecting));
		observer.observe(tile!);
		return () => observer.disconnect();
	});
</script>

<a
	bind:this={tile}
	href="/livestream/{camera.id}"
	class="group min-w-0 bg-background focus-visible:-outline-offset-2 md:max-lg:last:odd:col-span-2 lg:last:[grid-column:span_var(--last)]"
>
	<div class="tile flex size-full flex-col">
		<div class="picture relative aspect-video shrink-0 bg-black text-neutral-400">
			<LivePicture {live} alt="" zones={camera.zones} small />
		</div>
		<div class="info flex min-w-0 flex-1 flex-col justify-center">
			<div class="flex items-baseline gap-2 px-4 py-3 md:px-5">
				<span
					class={[
						'size-1.5 self-center rounded-full',
						{ live: 'bg-success', connecting: 'bg-warning', offline: 'bg-danger' }[live.state]
					]}
				></span>
				<span class="min-w-0 flex-1 truncate font-medium group-hover:underline" title={camera.name}>
					{camera.name}
				</span>
				<span class="first ml-1 max-w-1/2 truncate text-muted-foreground" title={first.name}>
					{camera.zones.length > 0 ? first.name : ''}
					<span class="font-semibold text-foreground">
						{(first.direction ? live.today : live.now)[first.id]?.toLocaleString() ?? '–'}
					</span>
					{first.direction ? `${first.direction} today` : 'now'}
				</span>
			</div>
			<div class="counts hidden min-h-0 flex-1 overflow-hidden px-5 pt-2 pb-3">
				<ZoneCounts zones={camera.zones} counts={live.today} now={live.now} />
			</div>
		</div>
	</div>
</a>

<style>
	/* The tiles fill the window: a picture as large as possible, and the counts where there is room for them. */
	@media (width >= 64rem) {
		a,
		.info {
			container-type: size;
		}
		.picture {
			max-height: calc(100% - 2.75rem);
		}
		@container (aspect-ratio > 2) {
			.tile {
				flex-direction: row;
			}
			.picture {
				max-width: calc(100% - 15rem);
				max-height: none;
			}
		}
		@container (height > 8rem) {
			.first {
				display: none;
			}
			.counts {
				display: flex;
			}
		}
	}
</style>

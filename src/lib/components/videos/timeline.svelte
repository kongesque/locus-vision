<script lang="ts">
	import { apiResponse, errorMessage } from '#lib/api.ts';
	import { formatClock, formatMb } from '#lib/format.ts';
	import { labelsIn, objectsOverTime, type VideoData } from '#lib/timeline.ts';

	interface Props {
		taskId: string;
		/** Position and length of the video in seconds. The length is 0 until it is known. */
		time: number;
		duration: number;
		onseek: (seconds: number) => void;
	}

	let { taskId, time, duration, onseek }: Props = $props();

	/** Long videos have hundreds of MB of data, too much for a phone. */
	const MAX_MB = 25;
	const MAX_PARTS = 200;

	let data = $state.raw<VideoData>();
	let error = $state('');
	let largeMb = $state(0);
	let label = $state('');
	let hovered = $state<number>();

	/** Short videos have fewer frames than this chart has room for. */
	const parts = $derived(Math.min(MAX_PARTS, data?.frames.length ?? 1));
	const labels = $derived(data ? labelsIn(data) : []);
	const counts = $derived(data ? objectsOverTime(data, parts, label) : []);
	const length = $derived(duration || data?.frames.at(-1)?.timestamp || 0);
	const max = $derived(Math.max(...counts, 1));

	$effect(() => {
		load(MAX_MB);
	});

	async function load(maxMb: number) {
		error = '';
		largeMb = 0;
		try {
			const response = await apiResponse(`/api/videos/${taskId}/data`);
			const mb = Number(response.headers.get('Content-Length')) / 1024 ** 2;
			if (mb > maxMb) {
				largeMb = mb;
				await response.body?.cancel();
				return;
			}
			data = await response.json();
		} catch (e) {
			error = errorMessage(e);
		}
	}

	function partAt(e: PointerEvent & { currentTarget: SVGSVGElement }): number {
		const box = e.currentTarget.getBoundingClientRect();
		const part = Math.floor(((e.clientX - box.left) / box.width) * parts);
		return Math.min(parts - 1, Math.max(0, part));
	}
</script>

<section class="card grid gap-3">
	<div class="row">
		<h2 class="section-title">Objects in view</h2>
		{#if labels.length > 1}
			<select class="input h-8 w-auto" bind:value={label} aria-label="Kind of object">
				<option value="">All objects</option>
				{#each labels as name (name)}
					<option value={name}>{name}</option>
				{/each}
			</select>
		{/if}
	</div>

	{#if error}
		<p class="notice notice-danger" role="alert">{error}</p>
	{:else if largeMb}
		<div class="row">
			<p>The data of this video is large ({formatMb(largeMb)}).</p>
			<button class="btn" onclick={() => load(Infinity)}>Load it</button>
		</div>
	{:else if data}
		<div>
			<!-- For the mouse only: the player has its own time slider. -->
			<svg
				viewBox="0 0 {parts} {max}"
				preserveAspectRatio="none"
				class="h-20 w-full cursor-pointer border-b"
				shape-rendering="crispEdges"
				role="img"
				aria-label="Objects in view over time, at most {Math.max(...counts)} at once"
				onpointermove={(e) => (hovered = partAt(e))}
				onpointerleave={() => (hovered = undefined)}
				onpointerdown={(e) => onseek((partAt(e) / parts) * length)}
			>
				<rect width={parts} height={max} fill="transparent" />
				{#each counts as count, i (i)}
					{#if count > 0}
						<rect
							x={i}
							y={max - count}
							width="1"
							height={count}
							class="fill-accent"
							opacity={i === hovered ? 1 : 0.6}
						/>
					{/if}
				{/each}
				{#if length}
					<line
						x1={(time / length) * parts}
						x2={(time / length) * parts}
						y2={max}
						class="stroke-foreground"
						stroke-width="2"
						vector-effect="non-scaling-stroke"
					/>
				{/if}
			</svg>
			<p class="note mt-1 flex justify-between tabular-nums">
				{#if hovered === undefined}
					<span>0:00</span>
					<span>Most at once: {Math.max(...counts)}</span>
					<span>{formatClock(length)}</span>
				{:else}
					<span>{formatClock((hovered / parts) * length)}</span>
					<span>{counts[hovered]} in view</span>
				{/if}
			</p>
		</div>
	{:else}
		<p class="text-muted-foreground">Loading</p>
	{/if}
</section>

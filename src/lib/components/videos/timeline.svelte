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
	const PARTS = 200;

	let data = $state.raw<VideoData>();
	let error = $state('');
	let largeMb = $state(0);
	let label = $state('');
	let hovered = $state<number>();
	let request: AbortController | undefined;

	const labels = $derived(data ? labelsIn(data) : []);
	const counts = $derived(data ? objectsOverTime(data, PARTS, label) : []);
	const length = $derived(duration || data?.frames.at(-1)?.timestamp || 0);
	const max = $derived(Math.max(...counts, 1));
	const bars = $derived(
		counts.map((count, i) => (count ? `M${i} ${max}v${-count}h1v${count}Z` : '')).join('')
	);

	$effect(() => {
		load(taskId, MAX_MB);
		return () => request?.abort();
	});

	async function load(id: string, maxMb: number) {
		request?.abort();
		const next = new AbortController();
		request = next;
		error = '';
		largeMb = 0;
		try {
			const response = await apiResponse(`/api/videos/${id}/data`, next.signal);
			const mb = Number(response.headers.get('Content-Length')) / 1024 ** 2;
			if (next.signal.aborted) return;
			if (mb > maxMb) {
				largeMb = mb;
				await response.body?.cancel();
				return;
			}
			const result = await response.json();
			if (!next.signal.aborted) data = result;
		} catch (e) {
			if (!next.signal.aborted) error = errorMessage(e);
		}
	}

	function partAt(e: PointerEvent & { currentTarget: SVGSVGElement }): number {
		const box = e.currentTarget.getBoundingClientRect();
		const part = Math.floor(((e.clientX - box.left) / box.width) * PARTS);
		return Math.min(PARTS - 1, Math.max(0, part));
	}
</script>

<section class="pane grid shrink-0 gap-3 pt-3!">
	<div class="row">
		<h2 class="section-title">Objects in view</h2>
		{#if labels.length > 1}
			<select class="input input-quiet -mr-2" bind:value={label} aria-label="Kind of object">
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
			<p>Timeline data is {formatMb(largeMb)}.</p>
			<button class="btn" onclick={() => load(taskId, Infinity)}>Load timeline</button>
		</div>
	{:else if data}
		<div>
			<!-- Keyboard seeking uses the player’s native time slider. -->
			<svg
				viewBox="0 0 {PARTS} {max}"
				preserveAspectRatio="none"
				class="h-20 w-full cursor-pointer border-b"
				shape-rendering="crispEdges"
				role="img"
				aria-label="Objects in view over time, at most {Math.max(...counts)} at once"
				onpointermove={(e) => {
					if (e.pointerType !== 'touch') hovered = partAt(e);
				}}
				onpointerleave={() => (hovered = undefined)}
				onpointerup={(e) => onseek((partAt(e) / PARTS) * length)}
			>
				<rect width={PARTS} height={max} fill="transparent" />
				<path d={bars} class="fill-accent/70" />
				{#if hovered !== undefined}
					<rect
						x={hovered}
						y={max - counts[hovered]}
						width="1"
						height={counts[hovered]}
						class="fill-accent"
					/>
				{/if}
				{#if length}
					<line
						x1={(time / length) * PARTS}
						x2={(time / length) * PARTS}
						y2={max}
						class="stroke-foreground"
						stroke-width="2"
						vector-effect="non-scaling-stroke"
					/>
				{/if}
			</svg>
			<p class="note mt-1 flex justify-between gap-2">
				<span>0:00</span>
				<span>
					{hovered === undefined
						? `Peak: ${Math.max(...counts)}`
						: `${formatClock((hovered / PARTS) * length)} · ${counts[hovered]} in view`}
				</span>
				<span>{formatClock(length)}</span>
			</p>
		</div>
	{:else}
		<p class="text-muted-foreground">Loading</p>
	{/if}
</section>

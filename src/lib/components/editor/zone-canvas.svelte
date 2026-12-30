<script lang="ts">
	import type { Point, Zone } from '#lib/types.ts';

	interface Props {
		zones: Zone[];
		selectedId: string | null;
		tool: Zone['type'];
		/** Points of the shape that is being drawn */
		draft: Point[];
		draftColor: string;
		onfinish: () => void;
		/** Called once before a shape is changed, for undo */
		onedit: () => void;
	}

	let {
		zones = $bindable(),
		selectedId = $bindable(),
		tool,
		draft = $bindable(),
		draftColor,
		onfinish,
		onedit
	}: Props = $props();

	const CLOSE_DISTANCE = 14;
	const STEP = 0.01;
	const ARROWS: Record<string, [number, number]> = {
		ArrowLeft: [-STEP, 0],
		ArrowRight: [STEP, 0],
		ArrowUp: [0, -STEP],
		ArrowDown: [0, STEP]
	};

	let svg = $state<SVGSVGElement>();
	let width = $state(0);
	let height = $state(0);
	let cursor = $state<Point | null>(null);
	/** Index of the point of the selected zone that is being dragged */
	let dragged = $state<number | null>(null);
	let pointer: number | null = null;

	const selected = $derived(zones.find((zone) => zone.id === selectedId));

	const clamp = (value: number) => Math.min(1, Math.max(0, value));

	function toPoint(e: PointerEvent): Point {
		const box = svg!.getBoundingClientRect();
		return {
			x: clamp((e.clientX - box.left) / box.width),
			y: clamp((e.clientY - box.top) / box.height)
		};
	}

	function toPixels(points: Point[]): string {
		return points.map((p) => `${p.x * width},${p.y * height}`).join(' ');
	}

	function distance(a: Point, b: Point): number {
		return Math.hypot((a.x - b.x) * width, (a.y - b.y) * height);
	}

	/** Where to write the directions: on the side of a line where they lead to. */
	function sides([a, b]: Point[]) {
		const dx = (b.x - a.x) * width;
		const dy = (b.y - a.y) * height;
		const offset = 20 / (Math.hypot(dx, dy) || 1);
		const x = ((a.x + b.x) / 2) * width;
		const y = ((a.y + b.y) / 2) * height;
		return [
			{ name: 'Out', x: x + dy * offset, y: y - dx * offset },
			{ name: 'In', x: x - dy * offset, y: y + dx * offset }
		];
	}

	function setPoints(points: Point[]) {
		zones = zones.map((zone) => (zone.id === selectedId ? { ...zone, points } : zone));
	}

	function draw(e: PointerEvent) {
		if (dragged !== null) {
			dragged = null;
			return;
		}
		if (pointer !== e.pointerId) return;
		pointer = null;
		const point = toPoint(e);
		if (selectedId) {
			selectedId = null;
			return;
		}
		if (tool === 'polygon' && draft.length >= 3 && distance(point, draft[0]) < CLOSE_DISTANCE) {
			onfinish();
			return;
		}
		draft = [...draft, point];
		if (tool === 'line' && draft.length === 2) onfinish();
	}

	function select(e: PointerEvent, zone: Zone) {
		if (draft.length > 0 || pointer !== e.pointerId) return;
		pointer = null;
		e.stopPropagation();
		selectedId = zone.id;
	}

	function startDrag(e: PointerEvent, index: number) {
		e.stopPropagation();
		pointer = null;
		onedit();
		dragged = index;
		svg!.setPointerCapture(e.pointerId);
	}

	function insertPoint(e: PointerEvent, index: number, point: Point) {
		startDrag(e, index);
		setPoints(selected!.points.toSpliced(index, 0, point));
	}

	function move(e: PointerEvent) {
		cursor = toPoint(e);
		if (dragged !== null && selected) setPoints(selected.points.with(dragged, cursor));
	}

	function moveByKey(e: KeyboardEvent, index: number) {
		const arrow = ARROWS[e.key];
		if (!arrow || !selected) return;
		e.preventDefault();
		if (!e.repeat) onedit();
		const { x, y } = selected.points[index];
		setPoints(selected.points.with(index, { x: clamp(x + arrow[0]), y: clamp(y + arrow[1]) }));
	}
</script>

{#snippet shape(points: Point[], type: Zone['type'], color: string, strong: boolean)}
	{#if type === 'polygon'}
		<polygon
			points={toPixels(points)}
			fill={color}
			fill-opacity={strong ? 0.25 : 0.1}
			stroke={color}
			stroke-width={strong ? 3 : 2}
		/>
	{:else}
		<!-- The wide invisible line is easier to hit. -->
		<polyline points={toPixels(points)} stroke="transparent" stroke-width="20" />
		<polyline points={toPixels(points)} stroke={color} stroke-width={strong ? 4 : 3} />
		{#each sides(points) as side (side.name)}
			<text
				x={side.x}
				y={side.y}
				class="fill-white stroke-black [stroke-width:3px] text-sm font-medium [paint-order:stroke]"
				text-anchor="middle"
				dominant-baseline="central"
			>
				{side.name}
			</text>
		{/each}
	{/if}
{/snippet}

<svg
	bind:this={svg}
	bind:clientWidth={width}
	bind:clientHeight={height}
	class={['absolute inset-0 size-full select-none', !selectedId && 'cursor-crosshair']}
	fill="none"
	role="group"
	aria-label="Zones on the picture"
	onpointerdown={(e) => {
		if (e.button === 0 && e.isPrimary) pointer = e.pointerId;
	}}
	onpointermove={move}
	onpointerup={draw}
	onpointercancel={() => {
		pointer = null;
		dragged = null;
	}}
	onpointerleave={() => (cursor = null)}
>
	{#each zones as zone (zone.id)}
		<!-- Zones are also selected with the buttons in the list. -->
		<g role="presentation" onpointerup={(e) => select(e, zone)}>
			{@render shape(zone.points, zone.type, zone.color, zone.id === selectedId)}
		</g>
	{/each}

	{#if selected}
		{#if selected.type === 'polygon'}
			{#each selected.points as point, i (i)}
				{const next = $derived(selected.points[(i + 1) % selected.points.length])}
				{const middle = $derived({ x: (point.x + next.x) / 2, y: (point.y + next.y) / 2 })}
				<g
					class="cursor-copy touch-none"
					role="button"
					tabindex="0"
					aria-label="Insert a point after point {i + 1}"
					onpointerdown={(e) => insertPoint(e, i + 1, middle)}
					onkeydown={(e) => {
						if (e.key !== 'Enter' && e.key !== ' ') return;
						e.preventDefault();
						onedit();
						setPoints(selected.points.toSpliced(i + 1, 0, middle));
					}}
				>
					<circle cx={middle.x * width} cy={middle.y * height} r="12" fill="transparent" />
					<circle
						cx={middle.x * width}
						cy={middle.y * height}
						r="4"
						fill={selected.color}
						stroke="white"
					/>
				</g>
			{/each}
		{/if}
		{#each selected.points as point, i (i)}
			<g
				class="cursor-move touch-none"
				role="button"
				tabindex="0"
				aria-label="Point {i + 1} of {selected.name}. Move it with the arrow keys."
				onpointerdown={(e) => startDrag(e, i)}
				onkeydown={(e) => moveByKey(e, i)}
			>
				<circle cx={point.x * width} cy={point.y * height} r="13" fill="transparent" />
				<circle
					cx={point.x * width}
					cy={point.y * height}
					r="7"
					fill="white"
					stroke={selected.color}
					stroke-width="2"
				/>
			</g>
		{/each}
	{/if}

	{#if draft.length > 0}
		<polyline
			points={toPixels(cursor ? [...draft, cursor] : draft)}
			stroke={draftColor}
			stroke-width="3"
		/>
		{#each draft as point, i (i)}
			<circle
				cx={point.x * width}
				cy={point.y * height}
				r={i === 0 ? 7 : 4}
				fill="white"
				stroke={draftColor}
				stroke-width="2"
			/>
		{/each}
	{/if}
</svg>

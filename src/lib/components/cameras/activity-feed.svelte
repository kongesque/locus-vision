<script lang="ts">
	import { downloadText } from '#lib/download.ts';
	import {
		eventKey,
		eventsToCsv,
		eventsToJson,
		isAlert,
		typeLabel,
		type CameraEvent
	} from '#lib/events.ts';
	import { formatDate, relativeTime } from '#lib/format.ts';

	/** Newest first */
	let { events }: { events: CameraEvent[] } = $props();

	const TICK_MS = 30_000;

	let filter = $state('');
	/** The list as it was when the user paused it */
	let paused = $state.raw<CameraEvent[] | null>(null);
	let now = $state(Date.now());

	const list = $derived(paused ?? events);
	const types = $derived([...new Set(list.map((e) => e.type))].sort());
	const shown = $derived(list.filter((e) => !filter || e.type === filter));

	$effect(() => {
		const timer = setInterval(() => (now = Date.now()), TICK_MS);
		return () => clearInterval(timer);
	});

	function save(format: 'csv' | 'json') {
		const text = format === 'csv' ? eventsToCsv(shown) : eventsToJson(shown);
		downloadText(text, `events-${new Date().toISOString().slice(0, 10)}.${format}`);
	}
</script>

<section class="flex min-h-0 flex-1 flex-col rounded-xl border">
	<div class="row border-b py-2 pr-2 pl-4">
		<h2 class="section-title">Events</h2>
		<button class="btn btn-quiet" onclick={() => (paused = paused ? null : events)}>
			{paused ? 'Resume' : 'Pause'}
		</button>
		<select class="input mr-2 mb-1 w-full" bind:value={filter} aria-label="Show events">
			<option value="">All events</option>
			{#each types as type (type)}
				<option value={type}>{typeLabel(type)}</option>
			{/each}
		</select>
	</div>

	{#if shown.length > 0}
		<ul class="max-h-96 flex-1 divide-y overflow-y-auto lg:max-h-none">
			{#each shown as event (eventKey(event))}
				<li class="flex gap-3 px-4 py-2">
					<span class={['flex-1 wrap-anywhere', isAlert(event) && 'text-danger']}>
						{event.message}
					</span>
					<time
						class="note shrink-0 leading-5"
						title={formatDate(new Date(event.timestamp * 1000))}
					>
						{relativeTime(event.timestamp, now)}
					</time>
				</li>
			{/each}
		</ul>
		<div class="flex items-center gap-1 border-t p-1 text-muted-foreground">
			<span class="flex-1 pl-3">Download</span>
			<button class="btn btn-quiet" onclick={() => save('csv')}>CSV</button>
			<button class="btn btn-quiet" onclick={() => save('json')}>JSON</button>
		</div>
	{:else}
		<p class="p-4 text-muted-foreground">Events appear here when objects come into view.</p>
	{/if}
</section>

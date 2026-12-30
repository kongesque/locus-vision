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
	const types = $derived([...new Set([filter, ...list.map((e) => e.type)])].filter(Boolean).sort());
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

<section class="overflow-hidden rounded-xl border bg-surface" aria-labelledby="events-heading">
	<div class="flex items-center justify-between gap-2 px-4 py-2">
		<h2 id="events-heading" class="section-title">Events</h2>
		{#if list.length > 0 || paused}
			<button class="btn btn-quiet -mr-2" onclick={() => (paused = paused ? null : events)}>
				{paused ? 'Resume' : 'Pause'}
			</button>
		{/if}
	</div>
	{#if types.length > 1}
		<div class="px-4 pb-3">
			<select class="input" bind:value={filter} aria-label="Filter events">
				<option value="">All events</option>
				{#each types as type (type)}
					<option value={type}>{typeLabel(type)}</option>
				{/each}
			</select>
		</div>
	{/if}

	{#if shown.length > 0}
		<!-- svelte-ignore a11y_no_noninteractive_tabindex (Keyboard users need to focus this scroll region.) -->
		<div
			class="max-h-80 overflow-y-auto border-t focus-visible:-outline-offset-2"
			role="region"
			aria-label="Recent events"
			tabindex="0"
		>
			<ul class="divide-y">
				{#each shown as event (eventKey(event))}
					<li class="flex gap-3 px-4 py-2">
						<span class={['min-w-0 flex-1 wrap-anywhere', isAlert(event) && 'text-danger']}>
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
		</div>
		<div class="flex items-center gap-1 border-t px-2 py-1 text-muted-foreground">
			<span class="flex-1 pl-2">Download</span>
			<button class="btn btn-quiet" aria-label="Download events as CSV" onclick={() => save('csv')}>
				CSV
			</button>
			<button
				class="btn btn-quiet"
				aria-label="Download events as JSON"
				onclick={() => save('json')}
			>
				JSON
			</button>
		</div>
	{:else}
		<p class="px-4 pb-4 text-muted-foreground">
			{filter ? 'No events match this filter.' : 'No events yet.'}
		</p>
	{/if}
</section>

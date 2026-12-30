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
	import { formatDate, formatTime } from '#lib/format.ts';

	/** Newest first */
	let { events }: { events: CameraEvent[] } = $props();

	let filter = $state('');
	/** The list as it was when the user paused it */
	let paused = $state.raw<CameraEvent[] | null>(null);

	const list = $derived(paused ?? events);
	const types = $derived([...new Set([filter, ...list.map((e) => e.type)])].filter(Boolean).sort());
	const shown = $derived(list.filter((e) => !filter || e.type === filter));

	function save(format: 'csv' | 'json') {
		const text = format === 'csv' ? eventsToCsv(shown) : eventsToJson(shown);
		downloadText(text, `events-${new Date().toISOString().slice(0, 10)}.${format}`);
	}
</script>

<div class="bar">
	<h2 class="flex-1 font-semibold">Events</h2>
	{#if types.length > 1}
		<select class="input input-quiet min-w-0" bind:value={filter} aria-label="Filter events">
			<option value="">All</option>
			{#each types as type (type)}
				<option value={type}>{typeLabel(type)}</option>
			{/each}
		</select>
	{/if}
	{#if list.length > 0 || paused}
		<button class="btn btn-quiet" onclick={() => (paused = paused ? null : events)}>
			{paused ? 'Resume' : 'Pause'}
		</button>
	{/if}
</div>

{#if shown.length > 0}
	<!-- svelte-ignore a11y_no_noninteractive_tabindex (Keyboard users need to focus this scroll region.) -->
	<div
		class="flex-1 [scrollbar-gutter:stable] overflow-y-auto py-2 focus-visible:-outline-offset-2 max-lg:max-h-96"
		role="region"
		aria-label="Recent events"
		tabindex="0"
	>
		<ul class="text-[0.8125rem]">
			{#each shown as event (eventKey(event))}
				{const date = $derived(new Date(event.timestamp * 1000))}
				<li class="flex gap-3 py-1.5 pr-2 pl-4 md:pr-3 md:pl-5">
					<span class={['min-w-0 flex-1 wrap-anywhere', isAlert(event) && 'text-danger']}>
						{event.message}
					</span>
					<time class="shrink-0 text-muted-foreground" title={formatDate(date)}>
						{formatTime(date)}
					</time>
				</li>
			{/each}
		</ul>
	</div>
	<div class="flex items-center border-t py-1 pr-2 pl-4 md:pr-3 md:pl-5">
		<span class="note flex-1">Download</span>
		<button class="btn btn-quiet" aria-label="Download events as CSV" onclick={() => save('csv')}>
			CSV
		</button>
		<button class="btn btn-quiet" aria-label="Download events as JSON" onclick={() => save('json')}>
			JSON
		</button>
	</div>
{:else}
	<p class="px-4 py-3.5 text-muted-foreground md:pl-5">
		{filter ? 'No events match this filter.' : 'No events yet'}
	</p>
{/if}

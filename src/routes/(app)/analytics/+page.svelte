<script lang="ts">
	import { page } from '$app/state';
	import { Action } from '#lib/action.svelte.ts';
	import {
		averageDwell,
		formatHour,
		type HeatmapGrid,
		type HourRow,
		type PeakHours,
		type Report,
		type Usual,
		usualText
	} from '#lib/analytics.ts';
	import { api, apiResponse, errorMessage } from '#lib/api.ts';
	import { loadCameras } from '#lib/cameras.svelte.ts';
	import Heatmap from '#lib/components/analytics/heatmap.svelte';
	import HoursChart from '#lib/components/analytics/hours-chart.svelte';
	import Empty from '#lib/components/empty.svelte';
	import Page from '#lib/components/page.svelte';
	import Stat from '#lib/components/stat.svelte';
	import { downloadText } from '#lib/download.ts';
	import { formatDate, formatDuration } from '#lib/format.ts';
	import type { Camera } from '#lib/types.ts';
	import { pageVisible } from '#lib/visibility.ts';
	import { countsOf } from '#lib/zones.ts';
	import { onMount } from 'svelte';

	/** `ago` is for a single day. */
	const PERIODS: { label: string; days: number; ago?: number }[] = [
		{ label: 'Today', days: 1, ago: 0 },
		{ label: 'Yesterday', days: 1, ago: 1 },
		{ label: 'Last 7 days', days: 7 },
		{ label: 'Last 30 days', days: 30 }
	];
	const REFRESH_MS = 60_000;
	const MAX_ROWS = 50;

	let cameras = $state.raw<Camera[]>();
	let cameraId = $state('');
	let countId = $state('');
	let period = $state.raw(PERIODS[0]);
	let report = $state.raw<Report & { range: string; weekday: string }>();
	let error = $state('');
	const save = new Action();

	const camera = $derived(cameras?.find((c) => c.id === cameraId));
	const counts = $derived(countsOf(camera?.zones ?? []));
	const count = $derived(counts.find((c) => c.id === countId) ?? counts[0]);
	const what = $derived(count.direction ? 'crossing' : 'visit');

	onMount(async () => {
		try {
			cameras = (await loadCameras()).filter((c) => c.status !== 'draft');
			const wanted = page.url.searchParams.get('camera');
			cameraId = (cameras.find((c) => c.id === wanted) ?? cameras[0])?.id ?? '';
		} catch (e) {
			error = errorMessage(e);
		}
	});

	async function load(signal: AbortSignal) {
		const now = new Date();
		const day = new Date(now.getFullYear(), now.getMonth(), now.getDate() - (period.ago ?? 0));
		const date = [day.getFullYear(), day.getMonth() + 1, day.getDate()]
			.map((part) => String(part).padStart(2, '0'))
			.join('-');
		const single = period.ago !== undefined;
		const start = new Date(now.getTime() - period.days * 86_400_000).toISOString();
		const which = new URLSearchParams({
			camera_id: cameraId,
			zone_id: count.zoneId,
			...(count.direction && { direction: count.direction })
		});
		const range = new URLSearchParams({
			// Without a time zone, these are times of the server.
			start_time: single ? `${date}T00:00:00` : start,
			end_time: single ? `${date}T23:59:59.999` : now.toISOString()
		}).toString();
		try {
			const [{ data: rows }, peak, heatmap, usual] = await Promise.all([
				api<{ data: HourRow[] }>(`/api/analytics/export?${which}&${range}`, { signal }),
				api<PeakHours>(`/api/analytics/peak-hours?${which}&${range}`, { signal }),
				api<HeatmapGrid>(`/api/analytics/heatmap?${which}&${range}`, { signal }),
				single ? api<Usual>(`/api/analytics/usual?${which}&day=${date}`, { signal }) : undefined
			]);
			if (signal.aborted) return;
			const weekday = day.toLocaleDateString('en', { weekday: 'long' });
			report = { rows, peak, heatmap, usual, range, weekday };
			error = '';
		} catch (e) {
			if (!signal.aborted) error = errorMessage(e);
		}
	}

	$effect(() => {
		if (!cameraId) return;
		const request = new AbortController();
		report = undefined;
		error = '';
		load(request.signal);
		const timer = setInterval(() => pageVisible() && load(request.signal), REFRESH_MS);
		return () => {
			clearInterval(timer);
			request.abort();
		};
	});

	function download(format: 'csv' | 'json') {
		if (!report) return;
		const { range } = report;
		const filename = `visits-${camera?.name}.${format}`;
		save.run(async () => {
			const response = await apiResponse(
				`/api/analytics/export?camera_id=${cameraId}&${range}&format=${format}`
			);
			downloadText(await response.text(), filename);
		});
	}
</script>

{#snippet zoneSelect(className: string)}
	{#if counts.length > 1}
		<select
			class={['input input-quiet', className]}
			aria-label="Zone or line"
			value={count.id}
			onchange={(e) => (countId = e.currentTarget.value)}
		>
			{#each counts as { id, name, direction } (id)}
				<option value={id}>{name}{direction ? `, ${direction}` : ''}</option>
			{/each}
		</select>
	{/if}
{/snippet}

<Page title="Analytics" full error={error || save.error} loading={!report && cameras?.length !== 0}>
	{#snippet actions()}
		{#if cameras?.length}
			<select
				class="input input-quiet max-w-32 min-w-0 sm:max-w-52 md:max-w-64"
				aria-label="Camera"
				title={camera?.name}
				bind:value={cameraId}
			>
				{#each cameras as { id, name } (id)}
					<option value={id}>{name}</option>
				{/each}
			</select>
			{@render zoneSelect('max-w-52 max-sm:hidden')}
			<select class="input input-quiet" aria-label="Period" bind:value={period}>
				{#each PERIODS as option (option.label)}
					<option value={option}>{option.label}</option>
				{/each}
			</select>
		{/if}
	{/snippet}

	{#if cameras?.length === 0}
		<Empty text="No cameras yet">
			<p>Set up a <a class="link" href="/livestream">camera</a> to see its activity.</p>
		</Empty>
	{:else if report}
		{const { rows, peak, heatmap, usual, weekday } = $derived(report)}
		<div class="flex border-b px-2 py-1 empty:hidden sm:hidden">
			{@render zoneSelect('max-w-full')}
		</div>
		<dl class={['panes border-b', count.direction ? 'grid-cols-2' : 'grid-cols-3']}>
			<Stat
				label={count.direction ? `Crossings ${count.direction}` : 'Visits'}
				value={peak.total_events.toLocaleString()}
			/>
			<Stat label="Busiest hour" value={peak.total_events ? formatHour(peak.peak_hour) : '—'} />
			{#if !count.direction}
				<Stat
					label="Average stay"
					value={rows.length > 0 ? formatDuration(averageDwell(rows)) : '—'}
				/>
			{/if}
		</dl>
		<div class="panes flex-1 lg:grid-cols-2">
			<div class="pane grid grid-cols-1 content-start gap-8">
				<HoursChart
					{peak}
					{what}
					{usual}
					text={usual && usualText(usual, weekday, period.ago === 0)}
				/>
				{#if rows.length > 0}
					<section>
						<div class="row mb-1">
							<h2 class="section-title">By hour</h2>
							<div class="-mr-2 flex">
								{#each ['csv', 'json'] as const as format (format)}
									<button
										class="btn btn-quiet uppercase"
										title="Download all zones and lines as {format.toUpperCase()}"
										disabled={save.busy}
										onclick={() => download(format)}
									>
										{format}
									</button>
								{/each}
							</div>
						</div>
						<!-- svelte-ignore a11y_no_noninteractive_tabindex (Keyboard users need to focus this scroll region.) -->
						<div
							class="max-h-96 overflow-auto focus-visible:-outline-offset-2"
							role="region"
							aria-label="By hour"
							tabindex="0"
						>
							<table class="table">
								<thead class="sticky top-0 bg-background">
									<tr>
										<th>Hour</th>
										<th class="number">{count.direction ? 'Crossings' : 'Visits'}</th>
										{#if !count.direction}<th class="number">Average stay</th>{/if}
									</tr>
								</thead>
								<tbody>
									{#each rows.slice(0, MAX_ROWS) as row (row.bucket)}
										<tr>
											<td>{formatDate(new Date(row.bucket))}</td>
											<td class="number">{row.visits.toLocaleString()}</td>
											{#if row.avg_dwell_time !== null}
												<td class="number whitespace-nowrap">
													{formatDuration(row.avg_dwell_time)}
												</td>
											{/if}
										</tr>
									{/each}
								</tbody>
							</table>
						</div>
						{#if rows.length > MAX_ROWS}
							<p class="note mt-2">
								The newest {MAX_ROWS} of {rows.length.toLocaleString()} rows. The download has all.
							</p>
						{/if}
					</section>
				{/if}
			</div>
			<Heatmap grid={heatmap} zones={camera?.zones ?? []} />
		</div>
	{/if}
</Page>

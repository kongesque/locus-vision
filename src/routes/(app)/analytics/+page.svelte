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
	import { canEdit } from '#lib/permissions.ts';
	import type { Camera } from '#lib/types.ts';
	import { pageVisible } from '#lib/visibility.ts';
	import { onMount } from 'svelte';

	let { data } = $props();

	/** `ago` is for a single day. */
	const PERIODS: { label: string; days: number; ago?: number }[] = [
		{ label: 'Today', days: 1, ago: 0 },
		{ label: 'Yesterday', days: 1, ago: 1 },
		{ label: 'Last 7 days', days: 7 },
		{ label: 'Last 30 days', days: 30 }
	];
	const REFRESH_MS = 60_000;
	const MAX_ROWS = 50;
	const DIRECTIONS = { in: 'A to B', out: 'B to A' };

	let cameras = $state.raw<Camera[]>();
	let cameraId = $state('');
	let period = $state.raw(PERIODS[0]);
	let report = $state.raw<Report & { range: string; weekday: string }>();
	let error = $state('');
	const save = new Action();

	const camera = $derived(cameras?.find((c) => c.id === cameraId));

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
		const range = new URLSearchParams({
			camera_id: cameraId,
			// Without a time zone, these are times of the server.
			start_time: single ? `${date}T00:00:00` : start,
			end_time: single ? `${date}T23:59:59.999` : now.toISOString()
		}).toString();
		try {
			const [{ data: rows }, peak, heatmap, usual] = await Promise.all([
				api<{ data: HourRow[] }>(`/api/analytics/export?${range}`, { signal }),
				api<PeakHours>(`/api/analytics/peak-hours?${range}`, { signal }),
				api<HeatmapGrid>(`/api/analytics/heatmap?${range}`, { signal }),
				single
					? api<Usual>(`/api/analytics/usual?camera_id=${cameraId}&day=${date}`, { signal })
					: undefined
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
			const response = await apiResponse(`/api/analytics/export?${range}&format=${format}`);
			downloadText(await response.text(), filename);
		});
	}
</script>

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
	{:else if report && camera && !camera.zones.length && !report.peak.total_events}
		<div class="panes lg:grid-cols-2">
			<section class="pane">
				<h2 class="section-title mb-2">No zones or lines set up</h2>
				<p class="max-w-sm text-muted-foreground">
					This camera counts across the whole picture. A zone measures visits and time inside. A
					line counts crossings.
				</p>
				{#if canEdit(data.user)}
					<a class="link mt-3 inline-flex min-h-11 items-center" href="/create/{camera.id}">
						Edit zones
					</a>
				{/if}
			</section>
			<Heatmap grid={report.heatmap} zones={[]} />
		</div>
	{:else if report}
		{const { rows, peak, heatmap, usual, weekday } = $derived(report)}
		<dl class="panes grid-cols-3 border-b">
			<Stat label="Busiest hour" value={peak.total_events ? formatHour(peak.peak_hour) : '—'} />
			<Stat label="Visits and crossings" value={peak.total_events.toLocaleString()} />
			<Stat
				label="Average time in zone"
				value={rows.some((row) => row.avg_dwell_time !== null)
					? formatDuration(averageDwell(rows))
					: '—'}
			/>
		</dl>
		<div class="panes flex-1 lg:grid-cols-2">
			<div class="pane grid grid-cols-1 content-start gap-8">
				<HoursChart {peak} {usual} text={usual && usualText(usual, weekday, period.ago === 0)} />
				{#if rows.length > 0}
					<section>
						<div class="row mb-1">
							<h2 class="section-title">Zones and lines by hour</h2>
							<div class="-mr-2 flex">
								{#each ['csv', 'json'] as const as format (format)}
									<button
										class="btn btn-quiet uppercase"
										aria-label="Download as {format.toUpperCase()}"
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
							aria-label="Zones and lines by hour"
							tabindex="0"
						>
							<table class="table">
								<thead class="sticky top-0 bg-background">
									<tr>
										<th>Hour</th>
										<th>Zone</th>
										<th class="number">Count</th>
										<th class="number">Average time</th>
									</tr>
								</thead>
								<tbody>
									{#each rows.slice(0, MAX_ROWS) as row (`${row.bucket} ${row.zone_id} ${row.direction}`)}
										<tr>
											<td>{formatDate(new Date(row.bucket))}</td>
											<td class="wrap-anywhere">
												{row.zone}{row.direction ? `, ${DIRECTIONS[row.direction]}` : ''}
											</td>
											<td class="number">{row.visits.toLocaleString()}</td>
											<td class="number whitespace-nowrap">
												{row.avg_dwell_time === null ? '—' : formatDuration(row.avg_dwell_time)}
											</td>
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

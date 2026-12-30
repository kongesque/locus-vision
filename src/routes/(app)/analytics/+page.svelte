<script lang="ts">
	import { page } from '$app/state';
	import { Action } from '#lib/action.svelte.ts';
	import {
		averageDwell,
		formatHour,
		type HeatmapGrid,
		type HourRow,
		type PeakHours,
		type Report
	} from '#lib/analytics.ts';
	import { api, apiResponse, errorMessage } from '#lib/api.ts';
	import Heatmap from '#lib/components/analytics/heatmap.svelte';
	import HoursChart from '#lib/components/analytics/hours-chart.svelte';
	import Empty from '#lib/components/empty.svelte';
	import Page from '#lib/components/page.svelte';
	import Stat from '#lib/components/stat.svelte';
	import { downloadText } from '#lib/download.ts';
	import { formatDate, formatDuration } from '#lib/format.ts';
	import type { Camera } from '#lib/types.ts';
	import { onMount } from 'svelte';

	const PERIODS = [
		{ hours: 24, label: 'Last 24 hours' },
		{ hours: 24 * 7, label: 'Last 7 days' },
		{ hours: 24 * 30, label: 'Last 30 days' }
	];
	const MAX_ROWS = 50;
	const DIRECTIONS = { in: 'A to B', out: 'B to A' };

	let cameras = $state.raw<Camera[]>();
	let cameraId = $state('');
	let hours = $state(PERIODS[1].hours);
	let report = $state.raw<Report & { range: string }>();
	let error = $state('');
	const save = new Action();

	const camera = $derived(cameras?.find((c) => c.id === cameraId));

	onMount(async () => {
		try {
			cameras = (await api<Camera[]>('/api/cameras')).filter((c) => c.status !== 'draft');
			const wanted = page.url.searchParams.get('camera');
			cameraId = (cameras.find((c) => c.id === wanted) ?? cameras[0])?.id ?? '';
		} catch (e) {
			error = errorMessage(e);
		}
	});

	function query(): string {
		const end = new Date();
		const start = new Date(end.getTime() - hours * 3600 * 1000);
		return new URLSearchParams({
			camera_id: cameraId,
			start_time: start.toISOString(),
			end_time: end.toISOString()
		}).toString();
	}

	$effect(() => {
		if (!cameraId) return;
		const range = query();
		const request = new AbortController();
		report = undefined;
		error = '';
		Promise.all([
			api<{ data: HourRow[] }>(`/api/analytics/export?${range}`, { signal: request.signal }),
			api<PeakHours>(`/api/analytics/peak-hours?${range}`, { signal: request.signal }),
			api<HeatmapGrid>(`/api/analytics/heatmap?${range}`, { signal: request.signal })
		])
			.then(([{ data: rows }, peak, heatmap]) => {
				if (!request.signal.aborted) report = { rows, peak, heatmap, range };
			})
			.catch((e) => {
				if (!request.signal.aborted) error = errorMessage(e);
			});
		return () => request.abort();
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

<Page title="Analytics">
	{#snippet actions()}
		{#if cameras?.length}
			<label class="field min-w-0 flex-1 text-xs text-muted-foreground">
				Camera
				<select class="input max-w-64 text-foreground" bind:value={cameraId} title={camera?.name}>
					{#each cameras as { id, name } (id)}
						<option value={id}>{name}</option>
					{/each}
				</select>
			</label>
			<label class="field text-xs text-muted-foreground">
				Period
				<select class="input w-auto text-foreground" bind:value={hours}>
					{#each PERIODS as period (period.hours)}
						<option value={period.hours}>{period.label}</option>
					{/each}
				</select>
			</label>
		{/if}
	{/snippet}

	{#if error || save.error}
		<p class="notice notice-danger" role="alert">{error || save.error}</p>
	{/if}

	{#if cameras?.length === 0}
		<Empty text="No cameras yet">
			<p>Set up a <a class="link" href="/livestream">camera</a> to see its activity.</p>
		</Empty>
	{:else if report}
		{const { rows, peak, heatmap } = $derived(report)}
		<dl class="grid grid-cols-3 gap-px overflow-hidden rounded-xl border bg-border">
			<Stat label="Busiest hour" value={peak.total_events ? formatHour(peak.peak_hour) : '—'} />
			<Stat label="Visits and crossings" value={peak.total_events.toLocaleString()} />
			<Stat
				label="Time in zone"
				value={rows.some((row) => row.avg_dwell_time !== null)
					? formatDuration(averageDwell(rows))
					: '—'}
				note="Average"
			/>
		</dl>
		<div class="grid gap-4 *:min-w-0 lg:grid-cols-2">
			<div class="grid grid-cols-1 content-start gap-4">
				<HoursChart {peak} />
				{#if rows.length > 0}
					<section>
						<div class="row mb-2">
							<h2 class="section-title">Zones and lines by hour</h2>
							<div class="flex">
								<button class="btn btn-quiet" disabled={save.busy} onclick={() => download('csv')}>
									Download CSV
								</button>
								<button class="btn btn-quiet" disabled={save.busy} onclick={() => download('json')}>
									Download JSON
								</button>
							</div>
						</div>
						<!-- svelte-ignore a11y_no_noninteractive_tabindex (Keyboard users need to focus this scroll region.) -->
						<div
							class="table-frame max-h-96 overflow-y-auto focus-visible:-outline-offset-2"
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
											<td class="whitespace-nowrap">{formatDate(new Date(row.bucket))}</td>
											<td class="min-w-28 wrap-anywhere">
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
	{:else if !error}
		<p class="text-muted-foreground" role="status">Loading</p>
	{/if}
</Page>

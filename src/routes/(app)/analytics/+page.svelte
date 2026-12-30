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
	let report = $state.raw<Report>();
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
		let isCurrent = true;
		report = undefined;
		error = '';
		Promise.all([
			api<{ data: HourRow[] }>(`/api/analytics/export?${range}`),
			api<PeakHours>(`/api/analytics/peak-hours?${range}`),
			api<HeatmapGrid>(`/api/analytics/heatmap?${range}`)
		])
			.then(([{ data: rows }, peak, heatmap]) => {
				if (isCurrent) report = { rows, peak, heatmap };
			})
			.catch((e) => {
				if (isCurrent) error = errorMessage(e);
			});
		return () => (isCurrent = false);
	});

	function download(format: 'csv' | 'json') {
		save.run(async () => {
			const response = await apiResponse(`/api/analytics/export?${query()}&format=${format}`);
			downloadText(await response.text(), `visits-${camera?.name}.${format}`);
		});
	}
</script>

<Page title="Analytics">
	{#snippet actions()}
		{#if cameras?.length}
			<select class="input w-auto max-w-48" bind:value={cameraId} aria-label="Camera">
				{#each cameras as { id, name } (id)}
					<option value={id}>{name}</option>
				{/each}
			</select>
			<select class="input w-auto" bind:value={hours} aria-label="Period">
				{#each PERIODS as period (period.hours)}
					<option value={period.hours}>{period.label}</option>
				{/each}
			</select>
		{/if}
	{/snippet}

	{#if error || save.error}
		<p class="notice notice-danger" role="alert">{error || save.error}</p>
	{/if}

	{#if cameras?.length === 0}
		<Empty text="No cameras yet">
			<p>Visits to the zones of your <a class="link" href="/livestream">cameras</a> appear here.</p>
		</Empty>
	{:else if report}
		{const { rows, peak, heatmap } = $derived(report)}
		<div class="grid gap-4 sm:grid-cols-3">
			<Stat label="Visits to zones" value={peak.total_events.toLocaleString()} />
			<Stat
				label="Average time in a zone"
				value={rows.length ? formatDuration(averageDwell(rows)) : 'None'}
			/>
			<Stat label="Busiest hour" value={peak.total_events ? formatHour(peak.peak_hour) : 'None'} />
		</div>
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
									JSON
								</button>
							</div>
						</div>
						<div class="table-frame max-h-96 overflow-y-auto">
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
												{row.avg_dwell_time === null ? '' : formatDuration(row.avg_dwell_time)}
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
		<p class="text-muted-foreground">Loading</p>
	{/if}
</Page>

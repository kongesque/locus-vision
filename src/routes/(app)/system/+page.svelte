<script lang="ts">
	import { api } from '$lib/api';
	import Page from '$lib/components/page.svelte';
	import Stat from '$lib/components/stat.svelte';
	import { formatMb, plural } from '$lib/format';
	import { Polled } from '$lib/polled.svelte';
	import type { SystemStats } from '$lib/types';

	const polled = new Polled(() => api<SystemStats>('/api/system/stats'), 5000);
</script>

<Page title="System">
	{#if polled.error}<p class="notice notice-danger" role="alert">{polled.error}</p>{/if}

	{#if polled.data}
		{@const { system, storage, detector, cameras } = polled.data}
		{@const folders = [
			['Videos', formatMb(storage.videos.size_gb * 1024)],
			['Settings and events', formatMb(storage.database.size_mb)],
			['Analytics', formatMb(storage.duckdb.size_mb)],
			['Archived analytics', formatMb(storage.archives.size_mb)]
		]}
		<div class="grid grid-cols-2 gap-4 lg:grid-cols-4">
			<Stat
				label="Processor"
				value="{Math.round(system.cpu_percent)}%"
				percent={system.cpu_percent}
			/>
			<Stat
				label="Memory"
				value="{Math.round(system.memory_percent)}%"
				percent={system.memory_percent}
				note="{formatMb(system.memory_used_mb)} of {formatMb(system.memory_total_mb)}"
			/>
			<Stat
				label="Disk"
				value="{Math.round(storage.total.percent)}%"
				percent={storage.total.percent}
				note="{storage.total.free_gb} GB free of {storage.total.total_gb} GB"
			/>
			<Stat
				label="Detection time per frame"
				value={detector.inferences ? `${detector.inference_ms.p50} ms` : 'Not running'}
				note={detector.inferences
					? `Slowest 10%: over ${detector.inference_ms.p90} ms`
					: 'Nothing was analyzed in the last minute'}
			/>
		</div>

		<div class="grid items-start gap-6 lg:grid-cols-3">
			<section>
				<h2 class="section-title mb-2">Running cameras</h2>
				{#if cameras.length > 0}
					<div class="table-frame">
						<table class="table">
							<thead>
								<tr>
									<th>Camera</th>
									<th class="number">Per second</th>
									<th class="number">Frames</th>
								</tr>
							</thead>
							<tbody>
								{#each cameras as camera (camera.id)}
									<tr>
										<td class="wrap-anywhere">
											<a class="hover:underline" href="/livestream/{camera.id}">{camera.name}</a>
										</td>
										<td class="number">{camera.fps.toFixed(1)}</td>
										<td class="number">{camera.total_frames.toLocaleString()}</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				{:else}
					<p class="card text-muted-foreground">No camera is running</p>
				{/if}
			</section>

			<section>
				<h2 class="section-title mb-2">Storage</h2>
				<div class="table-frame">
					<table class="table">
						<thead>
							<tr>
								<th>Data</th>
								<th class="number">Size</th>
							</tr>
						</thead>
						<tbody>
							{#each folders as [label, size] (label)}
								<tr>
									<td>{label}</td>
									<td class="number">{size}</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
				<p class="note mt-2">{plural(storage.videos.file_count, 'file')} with videos and results</p>
			</section>

			<section>
				<h2 class="section-title mb-2">Processes</h2>
				<div class="table-frame">
					<table class="table">
						<thead>
							<tr>
								<th>Process</th>
								<th class="number">CPU</th>
								<th class="number">Memory</th>
							</tr>
						</thead>
						<tbody>
							{#each system.processes as process (process.pid)}
								<tr>
									<td>{process.name}</td>
									<td class="number">{Math.round(process.cpu_percent)}%</td>
									<td class="number">{formatMb(process.memory_mb)}</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
				<p class="note mt-2">100% CPU is one processor core.</p>
			</section>
		</div>

		<p class="note">
			The same numbers for Prometheus are at <a class="link" href="/api/metrics">/api/metrics</a>.
		</p>
	{:else if !polled.error}
		<p class="text-muted-foreground">Loading</p>
	{/if}
</Page>

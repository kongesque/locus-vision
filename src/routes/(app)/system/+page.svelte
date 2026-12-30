<script lang="ts">
	import { api } from '#lib/api.ts';
	import Page from '#lib/components/page.svelte';
	import Stat from '#lib/components/stat.svelte';
	import { formatMb, plural } from '#lib/format.ts';
	import { Polled } from '#lib/polled.svelte.ts';
	import type { SystemStats } from '#lib/types.ts';

	const polled = new Polled(() => api<SystemStats>('/api/system/stats'), 5000);
</script>

<Page title="System" full>
	{#if polled.error}<p class="notice notice-danger m-4" role="alert">{polled.error}</p>{/if}

	{#if polled.data}
		{const { system, storage, detector, cameras } = $derived(polled.data)}
		{const folders = $derived([
			['Videos', formatMb(storage.videos.size_gb * 1024)],
			['Settings, events and analytics', formatMb(storage.database.size_mb)]
		])}
		<dl class="panes grid-cols-2 border-b lg:grid-cols-4">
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
				label="Detection time"
				value={detector.inferences ? `${detector.inference_ms.p50} ms` : '—'}
				note={detector.inferences
					? `Slowest 10%: over ${detector.inference_ms.p90} ms`
					: 'No frames analyzed in the last minute'}
			/>
		</dl>

		<div class="panes flex-1 max-lg:content-start lg:grid-cols-[1.25fr_1fr_1fr]">
			<section class="pane">
				<h2 class="section-title mb-2">Running cameras</h2>
				{#if cameras.length > 0}
					<!-- svelte-ignore a11y_no_noninteractive_tabindex (Keyboard users need to focus this scroll region.) -->
					<div
						class="overflow-x-auto focus-visible:-outline-offset-2"
						role="region"
						aria-label="Running cameras"
						tabindex="0"
					>
						<table class="table">
							<thead>
								<tr>
									<th>Camera</th>
									<th class="number">FPS</th>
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
					<p class="text-muted-foreground">No cameras running</p>
				{/if}
			</section>

			<section class="pane">
				<h2 class="section-title mb-2">Storage</h2>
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
				<p class="note mt-2">{plural(storage.videos.file_count, 'file')} with videos and results</p>
			</section>

			<section class="pane">
				<h2 class="section-title mb-2">Processes</h2>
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
								<td class="wrap-anywhere">{process.name}</td>
								<td class="number">{Math.round(process.cpu_percent)}%</td>
								<td class="number">{formatMb(process.memory_mb)}</td>
							</tr>
						{/each}
					</tbody>
				</table>
				<p class="note mt-2">
					100% CPU is one processor core. Prometheus metrics at
					<a class="link" href="/api/metrics">/api/metrics</a>.
				</p>
			</section>
		</div>
	{:else if !polled.error}
		<p class="m-auto text-muted-foreground">Loading</p>
	{/if}
</Page>

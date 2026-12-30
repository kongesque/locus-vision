<script lang="ts">
	import { api } from '#lib/api.ts';
	import Page from '#lib/components/page.svelte';
	import Stat from '#lib/components/stat.svelte';
	import { formatMb } from '#lib/format.ts';
	import { Polled } from '#lib/polled.svelte.ts';
	import type { SystemStats } from '#lib/types.ts';

	const polled = new Polled(() => api<SystemStats>('/api/system/stats'), 5000);
</script>

<Page title="System" full>
	{#if polled.error}<p class="notice notice-danger m-4 md:mx-5" role="alert">{polled.error}</p>{/if}

	{#if polled.data}
		{const { system, disk, detector, cameras } = $derived(polled.data)}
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
				value="{Math.round(disk.percent)}%"
				percent={disk.percent}
				note="{disk.free_gb} GB free of {disk.total_gb} GB"
			/>
			<Stat
				label="Detection time"
				value={detector.inferences ? `${detector.inference_ms.p50} ms` : '—'}
				note={detector.inferences
					? `Slowest 10%: over ${detector.inference_ms.p90} ms`
					: 'No frames analyzed in the last minute'}
			/>
		</dl>

		<section class="pane">
			<h2 class="section-title mb-3">Running cameras</h2>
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
							</tr>
						</thead>
						<tbody>
							{#each cameras as camera (camera.id)}
								<tr>
									<td class="wrap-anywhere">
										<a
											class="inline-flex items-center hover:underline max-md:min-h-11"
											href="/livestream/{camera.id}"
										>
											{camera.name}
										</a>
									</td>
									<td class="number">{camera.fps.toFixed(1)}</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			{:else}
				<p class="text-muted-foreground">No cameras running</p>
			{/if}
			<p class="note mt-3">
				Prometheus metrics are at <a class="link" href="/api/metrics">/api/metrics</a>.
			</p>
		</section>
	{:else if !polled.error}
		<p class="m-auto text-muted-foreground">Loading</p>
	{/if}
</Page>

<script lang="ts">
	import { formatDate, parseUtc, plural } from '#lib/format.ts';
	import type { VideoTask } from '#lib/types.ts';
	import VideoStatus from './video-status.svelte';

	interface Props {
		tasks: VideoTask[];
		/** Adds a delete button */
		ondelete?: (task: VideoTask) => void;
	}

	let { tasks, ondelete }: Props = $props();
</script>

<table class="table">
	<thead class="hidden sm:table-header-group">
		<tr>
			<th>Video</th>
			<th class="hidden sm:table-cell">Status</th>
			<th class="number hidden md:table-cell">Length</th>
			<th class="number hidden sm:table-cell">Objects</th>
			<th class="hidden md:table-cell">Added</th>
			{#if ondelete}<th><span class="sr-only">Actions</span></th>{/if}
		</tr>
	</thead>
	<tbody>
		{#each tasks as task (task.id)}
			{const name = $derived(task.name || task.filename)}
			<tr class="group">
				<td class="w-full max-w-0">
					<div class="flex items-center gap-3">
						<div
							class="hidden aspect-video w-16 shrink-0 overflow-hidden rounded bg-muted sm:block"
						>
							{#if task.status === 'completed'}
								<img
									src="/api/videos/{task.id}/thumbnail"
									alt=""
									loading="lazy"
									class="size-full object-cover"
									onerror={(e) => (e.currentTarget as HTMLImageElement).remove()}
								/>
							{/if}
						</div>
						<a
							class="block min-w-0 flex-1 py-1 max-sm:flex max-sm:min-h-11 max-sm:flex-col max-sm:justify-center"
							href="/video-analytics/{task.id}"
							title={name}
						>
							<span class="block truncate font-medium group-hover:underline">{name}</span>
							<div class="mt-0.5 flex flex-wrap items-center gap-x-2 sm:hidden">
								<VideoStatus {task} />
								{#if task.total_count != null}<span class="note">
										{plural(task.total_count, 'object')}
									</span>{/if}
							</div>
						</a>
					</div>
				</td>
				<td class="hidden sm:table-cell"><VideoStatus {task} /></td>
				<td class="number hidden md:table-cell">{task.duration ?? ''}</td>
				<td class="number hidden sm:table-cell">{task.total_count?.toLocaleString() ?? ''}</td>
				<td class="hidden whitespace-nowrap md:table-cell">
					{formatDate(parseUtc(task.created_at))}
				</td>
				{#if ondelete}
					<td class="number">
						<button
							class="btn btn-quiet -mr-2 pointer-fine:opacity-0 pointer-fine:group-focus-within:opacity-100 pointer-fine:group-hover:opacity-100"
							aria-label="Delete {name}"
							onclick={() => ondelete(task)}
						>
							Delete
						</button>
					</td>
				{/if}
			</tr>
		{/each}
	</tbody>
</table>

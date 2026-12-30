<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { api } from '#lib/api.ts';
	import { loadCameras } from '#lib/cameras.svelte.ts';
	import ActivityFeed from '#lib/components/cameras/activity-feed.svelte';
	import LiveStatus from '#lib/components/cameras/live-status.svelte';
	import LiveHeatmap from '#lib/components/cameras/live-heatmap.svelte';
	import LivePicture from '#lib/components/cameras/live-picture.svelte';
	import ConfirmDialog from '#lib/components/confirm-dialog.svelte';
	import Icon from '#lib/components/icon.svelte';
	import Page from '#lib/components/page.svelte';
	import RenameDialog from '#lib/components/rename-dialog.svelte';
	import ZoneCounts from '#lib/components/zone-counts.svelte';
	import { canNotify, isAlert, notify, type CameraEvent } from '#lib/events.ts';
	import { formatDuration } from '#lib/format.ts';
	import { Live } from '#lib/live.svelte.ts';
	import { canEdit } from '#lib/permissions.ts';
	import { Polled } from '#lib/polled.svelte.ts';
	import type { Camera } from '#lib/types.ts';

	let { data } = $props();

	const id = page.params.taskId!;
	const path = `/api/cameras/${id}`;

	let width = $state(0);
	let height = $state(0);
	let screen = $state<HTMLElement>();
	let menu = $state<HTMLElement>();
	let showHeatmap = $state(false);
	let notifications = $state(false);
	let renaming = $state(false);
	let deleting = $state(false);

	const camera = new Polled(
		() => api<Camera>(path),
		10_000,
		() => true
	);
	const live = new Live(() => `/api/livestream/${id}`, { onevents });

	const zones = $derived(camera.data?.zones ?? []);
	const name = $derived(camera.data?.name ?? 'Camera');
	const hasOneWayLine = $derived(zones.some((z) => z.type === 'line' && z.direction !== 'both'));
	const details = $derived(
		[
			camera.data?.model_name,
			live.state === 'live' && live.uptime > 0 && `Uptime ${formatDuration(live.uptime)}`
		]
			.filter(Boolean)
			.join(' · ')
	);

	function onevents(events: CameraEvent[]) {
		if (!notifications || !document.hidden) return;
		for (const event of events.filter(isAlert)) notify(name, event);
	}

	async function toggleNotifications(e: Event & { currentTarget: HTMLInputElement }) {
		const checkbox = e.currentTarget;
		notifications = checkbox.checked && (await Notification.requestPermission()) === 'granted';
		checkbox.checked = notifications;
	}

	/** Closes the menu first, so that the focus returns to its button after the dialog. */
	function ask(open: () => void) {
		menu?.hidePopover();
		open();
	}

	async function rename(newName: string) {
		camera.data = await api<Camera>(path, { method: 'PUT', json: { name: newName } });
		await loadCameras();
	}

	async function remove() {
		await api(path, { method: 'DELETE' });
		await goto('/livestream');
	}
</script>

<Page title={name} back={{ href: '/livestream', label: 'Cameras' }} full {side}>
	{#snippet status()}
		{#if camera.data}<LiveStatus {live} />{/if}
	{/snippet}
	{#snippet actions()}
		{#if camera.data}
			{#if canEdit(data.user)}
				<a class="btn btn-quiet" href="/create/{id}">Edit zones</a>
			{/if}
			<button class="btn btn-quiet btn-icon" popovertarget="more" aria-label="More" title="More">
				<Icon name="ellipsis" />
			</button>
			<div bind:this={menu} id="more" popover class="menu">
				<a href="/analytics?camera={id}">Analytics</a>
				{#if canEdit(data.user)}
					<button onclick={() => ask(() => (renaming = true))}>Rename</button>
					<button class="text-danger" onclick={() => ask(() => (deleting = true))}>Delete</button>
				{/if}
			</div>
		{/if}
	{/snippet}

	{#if camera.error}<p class="notice notice-danger m-4" role="alert">{camera.error}</p>{/if}

	{#if camera.data}
		<div
			bind:this={screen}
			class="relative aspect-video min-h-0 shrink bg-black text-neutral-400 lg:shrink-[999]"
		>
			<LivePicture {live} alt="Live picture of {name}" {zones} bind:width bind:height />
			{#if showHeatmap && width}
				<LiveHeatmap points={live.points} {width} {height} />
			{/if}
		</div>
		<div class="flex shrink-0 items-center py-1 pr-2 pl-4 md:pr-3 md:pl-5">
			<p class="note min-w-0 flex-1 truncate">{details}</p>
			<button
				class={['btn btn-quiet btn-icon', showHeatmap && 'bg-muted text-foreground']}
				aria-pressed={showHeatmap}
				aria-label="Heatmap"
				title="Heatmap"
				onclick={() => (showHeatmap = !showHeatmap)}
			>
				<Icon name="flame" />
			</button>
			{#if document.fullscreenEnabled}
				<button
					class="btn btn-quiet btn-icon"
					aria-label="Full screen"
					title="Full screen"
					onclick={() => screen?.requestFullscreen()}
				>
					<Icon name="maximize" />
				</button>
			{/if}
		</div>
		<div class="@container flex min-h-32 flex-1 overflow-y-auto px-4 py-5 md:px-5">
			<ZoneCounts total={live.total} {zones} counts={live.counts} />
		</div>
	{:else if !camera.error}
		<p class="m-auto text-muted-foreground">Loading</p>
	{/if}
</Page>

{#snippet side()}
	<ActivityFeed events={live.events} />
	{#if hasOneWayLine && canNotify()}
		<label class="check shrink-0 border-t px-4 py-3 text-muted-foreground">
			<input type="checkbox" checked={notifications} onchange={toggleNotifications} />
			Wrong-way alerts while this tab is in the background
		</label>
	{/if}
{/snippet}

<RenameDialog bind:open={renaming} {name} onrename={rename} />
<ConfirmDialog
	bind:open={deleting}
	title="Delete camera"
	text={`“${name}” and its events will be deleted. This cannot be undone.`}
	button="Delete camera"
	onconfirm={remove}
/>

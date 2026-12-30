<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { api } from '#lib/api.ts';
	import { listenToCamera } from '#lib/camera-events.ts';
	import ActivityFeed from '#lib/components/cameras/activity-feed.svelte';
	import LiveView from '#lib/components/cameras/live-view.svelte';
	import ConfirmDialog from '#lib/components/confirm-dialog.svelte';
	import Page from '#lib/components/page.svelte';
	import RenameDialog from '#lib/components/rename-dialog.svelte';
	import Status from '#lib/components/status.svelte';
	import ZoneCounts from '#lib/components/zone-counts.svelte';
	import { canNotify, isAlert, mergeEvents, notify, type CameraEvent } from '#lib/events.ts';
	import { formatDuration } from '#lib/format.ts';
	import { canEdit } from '#lib/permissions.ts';
	import { Polled } from '#lib/polled.svelte.ts';
	import type { Camera, Point } from '#lib/types.ts';
	import { pageVisible } from '#lib/visibility.ts';

	interface StreamStatus {
		is_active: boolean;
		started_at: number | null;
		uptime_seconds: number;
		fps: number;
	}

	interface ZoneUpdate {
		type: 'zone_update';
		zone_counts: Record<string, number>;
		total_count: number;
		points: Point[];
	}

	let { data } = $props();

	const id = page.params.taskId!;
	const path = `/api/cameras/${id}`;

	let events = $state.raw<CameraEvent[]>([]);
	let counts = $state.raw<Record<string, number>>({});
	let total = $state<number>();
	let points = $state.raw<Point[]>([]);
	let width = $state(0);
	let height = $state(0);
	let view = $state<LiveView>();
	let notifications = $state(false);
	let renaming = $state(false);
	let deleting = $state(false);

	const camera = new Polled(
		() => api<Camera>(path),
		10_000,
		() => true
	);
	const live = new Polled(() => api<StreamStatus>(`/api/livestream/${id}/status`), 5000);

	const zones = $derived(camera.data?.zones ?? []);
	const name = $derived(camera.data?.name ?? 'Camera');
	const hasOneWayLine = $derived(zones.some((z) => z.type === 'line' && z.direction !== 'both'));
	const error = $derived(camera.error || live.error);
	const details = $derived(
		[
			camera.data?.model_name,
			width && `${width} × ${height}`,
			live.data?.is_active &&
				live.data.uptime_seconds > 0 &&
				`Uptime ${formatDuration(live.data.uptime_seconds)}`
		]
			.filter(Boolean)
			.join(' · ')
	);

	/** The picture stops when the stream was started again, for example after new settings. */
	let startedAt: number | null = null;
	$effect(() => {
		if (!live.data) return;
		const { is_active, started_at } = live.data;
		if (!is_active || (startedAt && started_at !== startedAt)) view?.reconnect();
		startedAt = started_at;
	});

	$effect(() => {
		if (!pageVisible() && !notifications) return;
		return listenToCamera(id, receive, loadEvents);
	});

	function receive(message: unknown) {
		const event = message as ZoneUpdate | CameraEvent;
		if ('zone_counts' in event) {
			counts = event.zone_counts;
			total = event.total_count;
			points = event.points;
			return;
		}
		events = mergeEvents(events, [event]);
		if (notifications && document.hidden && isAlert(event)) notify(name, event);
	}

	async function loadEvents() {
		const recent = await api<{ events: CameraEvent[] }>(
			`/api/livestream/${id}/recent-events?limit=200`
		).catch(() => null);
		if (recent) events = mergeEvents(events, recent.events);
	}

	async function toggleNotifications(e: Event & { currentTarget: HTMLInputElement }) {
		const checkbox = e.currentTarget;
		notifications = checkbox.checked && (await Notification.requestPermission()) === 'granted';
		checkbox.checked = notifications;
	}

	async function rename(newName: string) {
		camera.data = await api<Camera>(path, { method: 'PUT', json: { name: newName } });
	}

	async function remove() {
		await api(path, { method: 'DELETE' });
		await goto('/livestream');
	}
</script>

<Page title={name} back={{ href: '/livestream', label: 'Cameras' }}>
	{#snippet status()}
		{#if error}
			<Status kind="danger">Not connected</Status>
		{:else if live.data?.fps}
			<Status kind="success">Live · {live.data.fps.toFixed(1)} fps</Status>
		{:else if live.data?.is_active === false}
			<Status kind="neutral">Offline</Status>
		{:else if total !== undefined && (live.data?.uptime_seconds ?? 0) < 5}
			<Status kind="success">Live</Status>
		{:else if camera.data}
			<Status kind="warning">Connecting</Status>
		{/if}
	{/snippet}
	{#snippet actions()}
		{#if camera.data}
			<a class="btn btn-quiet" href="/analytics?camera={id}">Analytics</a>
		{/if}
		{#if canEdit(data.user) && camera.data}
			<button class="btn btn-quiet" onclick={() => (renaming = true)}>Rename</button>
			<button class="btn btn-quiet" onclick={() => (deleting = true)}>Delete</button>
			<a class="btn" href="/create/{id}">Edit zones</a>
		{/if}
	{/snippet}

	{#if error}<p class="notice notice-danger" role="alert">{error}</p>{/if}

	{#if camera.data}
		<div class="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_19rem] xl:gap-6">
			<div class="grid content-start gap-2">
				<LiveView bind:this={view} cameraId={id} {name} {details} {points} bind:width bind:height />
				{#if hasOneWayLine && canNotify()}
					<label class="check text-muted-foreground">
						<input type="checkbox" checked={notifications} onchange={toggleNotifications} />
						Send wrong-way alerts while this tab is in the background
					</label>
				{/if}
			</div>
			<div class="grid min-w-0 content-start gap-4">
				<ZoneCounts {total} {zones} {counts} />
				<ActivityFeed {events} />
			</div>
		</div>
	{:else if !error}
		<p class="text-muted-foreground">Loading</p>
	{/if}
</Page>

<RenameDialog bind:open={renaming} {name} onrename={rename} />
<ConfirmDialog
	bind:open={deleting}
	title="Delete camera"
	text={`“${name}” and its events will be deleted. This cannot be undone.`}
	button="Delete camera"
	onconfirm={remove}
/>

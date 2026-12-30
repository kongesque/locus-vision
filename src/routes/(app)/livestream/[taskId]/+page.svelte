<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { api } from '#lib/api.ts';
	import ActivityFeed from '#lib/components/cameras/activity-feed.svelte';
	import LiveStatus from '#lib/components/cameras/live-status.svelte';
	import LiveView from '#lib/components/cameras/live-view.svelte';
	import ConfirmDialog from '#lib/components/confirm-dialog.svelte';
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
		{#if camera.data}<LiveStatus {live} />{/if}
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

	{#if camera.error}<p class="notice notice-danger" role="alert">{camera.error}</p>{/if}

	{#if camera.data}
		<div class="grid grid-cols-1 gap-5 lg:grid-cols-[minmax(0,1fr)_19rem] xl:gap-6">
			<div class="grid content-start gap-2">
				<LiveView {live} {name} {zones} {details} bind:width bind:height />
				{#if hasOneWayLine && canNotify()}
					<label class="check text-muted-foreground">
						<input type="checkbox" checked={notifications} onchange={toggleNotifications} />
						Send wrong-way alerts while this tab is in the background
					</label>
				{/if}
			</div>
			<div class="grid min-w-0 content-start gap-4">
				<ZoneCounts total={live.total} {zones} counts={live.counts} />
				<ActivityFeed events={live.events} />
			</div>
		</div>
	{:else if !camera.error}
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

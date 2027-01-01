<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { api } from '#lib/api.ts';
	import { refreshCameras } from '#lib/cameras.svelte.ts';
	import { checkResult } from '#lib/check.ts';
	import ActivityFeed from '#lib/components/cameras/activity-feed.svelte';
	import LiveStatus from '#lib/components/cameras/live-status.svelte';
	import LivePicture from '#lib/components/cameras/live-picture.svelte';
	import ConfirmDialog from '#lib/components/confirm-dialog.svelte';
	import Icon from '#lib/components/icon.svelte';
	import MoreMenu from '#lib/components/more-menu.svelte';
	import Page from '#lib/components/page.svelte';
	import RenameDialog from '#lib/components/rename-dialog.svelte';
	import ZoneCounts from '#lib/components/zone-counts.svelte';
	import { canNotify, isAlert, notify, type CameraEvent } from '#lib/events.ts';
	import { formatSince } from '#lib/format.ts';
	import { Live } from '#lib/live.svelte.ts';
	import { canEdit } from '#lib/permissions.ts';
	import { Polled } from '#lib/polled.svelte.ts';
	import type { Camera, SavedCheck } from '#lib/types.ts';

	let { data } = $props();

	const id = page.params.taskId!;
	const path = `/api/cameras/${id}`;
	const back = { href: '/livestream', label: 'Cameras' };

	let screen = $state<HTMLElement>();
	let notifications = $state(false);
	let renaming = $state(false);
	let deleting = $state(false);

	const camera = new Polled(
		() => api<Camera>(path),
		10_000,
		() => true
	);
	const checks = new Polled(
		() => api<SavedCheck[]>(`${path}/checks`),
		10_000,
		() => true
	);
	const live = new Live(() => `/api/livestream/${id}`, { onevents });

	const zones = $derived(camera.data?.zones ?? []);
	/** Zones that somebody has counted by hand */
	const checked = $derived(
		(zones.length > 0 ? zones : [{ id: 'view', name: 'Whole picture' }]).flatMap(({ id, name }) => {
			const own = (checks.data ?? []).filter(({ count }) => count.split(':')[0] === id);
			return own.length > 0 ? [{ id, name, time: own[0].time, ...checkResult(own) }] : [];
		})
	);
	const name = $derived(camera.data?.name ?? 'Camera');
	const hasAlerts = $derived(
		zones.some((z) => (z.type === 'line' ? z.direction !== 'both' : z.max_objects != null))
	);
	function onevents(events: CameraEvent[]) {
		if (!notifications || !document.hidden) return;
		for (const event of events.filter(isAlert)) notify(name, event);
	}

	const fullScreen = () => screen?.requestFullscreen();

	async function toggleNotifications(e: Event & { currentTarget: HTMLInputElement }) {
		const checkbox = e.currentTarget;
		notifications = checkbox.checked && (await Notification.requestPermission()) === 'granted';
		checkbox.checked = notifications;
	}

	async function rename(newName: string) {
		camera.data = await api<Camera>(path, { method: 'PUT', json: { name: newName } });
		refreshCameras();
	}

	async function remove() {
		await api(path, { method: 'DELETE' });
		await goto('/livestream');
	}
</script>

<Page title={name} {back} full {side} error={camera.error} loading={!camera.data}>
	{#snippet status()}
		{#if camera.data}<LiveStatus {live} />{/if}
	{/snippet}
	{#snippet actions()}
		{#if camera.data}
			{#if document.fullscreenEnabled}
				<button
					class="btn btn-quiet btn-icon max-sm:hidden"
					aria-label="Full screen"
					title="Full screen"
					onclick={fullScreen}
				>
					<Icon name="maximize" />
				</button>
			{/if}
			{#if canEdit(data.user)}
				<a class="btn btn-quiet max-sm:hidden" href="/create/{id}">Edit zones</a>
			{/if}
			<MoreMenu>
				{#if document.fullscreenEnabled}
					<button class="sm:hidden" onclick={fullScreen}>Full screen</button>
				{/if}
				<a href="/analytics?camera={id}">Analytics</a>
				{#if canEdit(data.user)}
					<a class="sm:hidden" href="/create/{id}">Edit zones</a>
					<a href="/livestream/{id}/check">Check counts</a>
					<button onclick={() => (renaming = true)}>Rename</button>
					<button class="text-danger" onclick={() => (deleting = true)}>Delete</button>
				{/if}
			</MoreMenu>
		{/if}
	{/snippet}

	{#if camera.data}
		<div bind:this={screen} class="relative aspect-video min-h-0 bg-black text-neutral-400">
			<LivePicture {live} alt="Live picture of {name}" {zones} />
		</div>
		{#if live.state === 'live' && live.message}
			<p class="notice mx-4 mt-4 md:mx-5">{live.message}</p>
		{/if}
		<div class="@container flex min-h-32 flex-1 overflow-y-auto px-4 py-5 md:px-5">
			<ZoneCounts {zones} counts={live.today} now={live.now} />
		</div>
		{#each checked as { id, name, time, text, byHand, byLocus } (id)}
			<p class="note border-t px-4 py-3 md:px-5">
				{name}, counted by hand {formatSince(time * 1000)}: {text} ({byLocus} of {byHand})
			</p>
		{/each}
	{/if}
</Page>

{#snippet side()}
	<ActivityFeed events={live.events} />
	{#if hasAlerts && canNotify()}
		<label class="check shrink-0 border-t px-4 py-3 text-muted-foreground md:px-5">
			<input type="checkbox" checked={notifications} onchange={toggleNotifications} />
			Alerts while this tab is in the background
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

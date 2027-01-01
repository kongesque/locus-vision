<script lang="ts">
	import { beforeNavigate } from '$app/navigation';
	import { page } from '$app/state';
	import { Action } from '#lib/action.svelte.ts';
	import { api } from '#lib/api.ts';
	import { addRound, checkResult, ENOUGH } from '#lib/check.ts';
	import LivePicture from '#lib/components/cameras/live-picture.svelte';
	import LiveStatus from '#lib/components/cameras/live-status.svelte';
	import Page from '#lib/components/page.svelte';
	import { Live } from '#lib/live.svelte.ts';
	import { Polled } from '#lib/polled.svelte.ts';
	import type { Camera, SavedCheck } from '#lib/types.ts';
	import { pageVisible } from '#lib/visibility.ts';
	import { countsOf } from '#lib/zones.ts';
	import { onDestroy } from 'svelte';

	/** Locus counts a moment later than the eye. So the numbers are taken later, at both ends. */
	const LATER_MS = 1000;

	const id = page.params.taskId!;
	const path = `/api/cameras/${id}`;
	const back = { href: `/livestream/${id}`, label: 'Live camera' };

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
	const live = new Live(() => `/api/livestream/${id}`);
	const saving = new Action();

	let chosen = $state('');
	let step = $state<'ready' | 'counting' | 'comparing'>('ready');
	/** What was counted by hand, in this order */
	let taps = $state.raw<string[]>([]);
	/** Why this round cannot be used */
	let failed = $state('');
	/** The counts of Locus when this round began */
	let first: Record<string, number> | undefined;
	let latest: Record<string, number> = {};
	let adding = false;
	let timer: ReturnType<typeof setTimeout>;
	onDestroy(() => clearTimeout(timer));

	const zones = $derived(camera.data?.zones ?? []);
	const zone = $derived(zones.find((z) => z.id === chosen) ?? zones[0]);
	const counts = $derived(countsOf(zone ? [zone] : []));
	const saved = $derived(
		(checks.data ?? []).filter((check) => counts.some(({ id }) => id === check.count))
	);
	const result = $derived(saved.length > 0 ? checkResult(saved) : undefined);
	const objects = $derived(
		new Intl.ListFormat('en', { type: 'disjunction' }).format(
			(zone ? zone.classes : camera.data?.classes) ?? []
		) || 'object'
	);
	const where = $derived(
		zone?.type === 'line' ? 'crosses the line' : `comes into the ${zone ? 'zone' : 'picture'}`
	);

	const notice = $derived(failed || saving.error || (live.state === 'live' && live.message));
	const canStart = $derived(live.state === 'live' && !live.message && !saving.busy);

	const byHand = (count: string) => taps.filter((tap) => tap === count).length;

	$effect(() => {
		if (step === 'ready') return;
		const today = live.today;
		if (live.state !== 'live') stop('The camera was offline.');
		else if (live.message) stop(live.message);
		else if (!pageVisible()) stop('This page was in the background.');
		else if (counts.some(({ id }) => today[id] < latest[id])) stop('A new day began.');
		latest = today;
	});

	function stop(reason: string) {
		clearTimeout(timer);
		step = 'ready';
		failed = `${reason} This round does not count.`;
	}

	function start(add: boolean) {
		adding = add;
		saving.reset();
		failed = '';
		taps = [];
		latest = live.today;
		first = undefined;
		step = 'counting';
		timer = setTimeout(() => (first = latest), LATER_MS);
	}

	function finish() {
		step = 'comparing';
		timer = setTimeout(async () => {
			step = 'ready';
			const round = counts.map(({ id }) => ({
				count: id,
				by_hand: byHand(id),
				by_locus: latest[id] - first![id]
			}));
			await saving.run(async () => {
				// The rounds before do not fit any more if the camera was changed.
				if (adding) checks.data = await api<SavedCheck[]>(`${path}/checks`);
				const json = addRound(adding ? saved : [], round);
				checks.data = await api<SavedCheck[]>(`${path}/checks`, { method: 'PUT', json });
			});
		}, LATER_MS);
	}

	beforeNavigate(({ willUnload, cancel }) => {
		if (step === 'ready' || taps.length === 0) return;
		if (willUnload || !confirm('Leave without a result?')) cancel();
	});
</script>

<Page title="Check counts" {back} full error={camera.error || checks.error} loading={!camera.data}>
	{#snippet status()}<LiveStatus {live} />{/snippet}

	{#if camera.data && checks.data}
		<div class="relative aspect-video max-h-[55dvh] w-full shrink-0 bg-black text-neutral-400">
			<LivePicture
				{live}
				alt="Live picture of {camera.data.name}"
				zones={zone ? [zone] : []}
				byHand
			/>
		</div>
		<div class="mx-auto grid w-full max-w-xl gap-4 p-4 md:py-6">
			{#if step !== 'ready'}
				<div class="flex gap-3">
					{#each counts as { id, direction } (id)}
						<button
							class="btn h-24 flex-1 touch-manipulation flex-col gap-0 text-base"
							disabled={step === 'comparing'}
							onclick={() => (taps = [...taps, id])}
						>
							{direction === 'in' ? 'In' : direction === 'out' ? 'Out' : 'Came in'}
							<span class="text-3xl">{byHand(id)}</span>
						</button>
					{/each}
				</div>
				<div class="row">
					<button
						class="btn"
						disabled={taps.length === 0 || step === 'comparing'}
						onclick={() => (taps = taps.slice(0, -1))}
					>
						Undo
					</button>
					<span class="note" role="status">
						{step === 'comparing' ? 'Comparing' : 'Press Done when nobody is close.'}
					</span>
					<button
						class="btn btn-primary"
						disabled={taps.length === 0 || step === 'comparing'}
						onclick={finish}
					>
						Done
					</button>
				</div>
			{:else}
				{#if zones.length > 1}
					<label class="field">
						Zone or line
						<select
							class="input"
							value={zone?.id}
							onchange={(e) => (chosen = e.currentTarget.value)}
						>
							{#each zones as { id, name } (id)}<option value={id}>{name}</option>{/each}
						</select>
					</label>
				{/if}
				{#if notice}
					<p class="notice" role="alert">{notice}</p>
				{/if}
				{#if result}
					<div class="grid gap-1" role="status">
						<h2 class="page-title">{result.text}</h2>
						{#each saved as { count, by_hand, by_locus } (count)}
							{const direction = $derived(count.split(':')[1])}
							<p class="first-letter:uppercase">
								{direction ? `${direction}: ` : ''}Locus {by_locus}, you {by_hand}
							</p>
						{/each}
						<p class="text-muted-foreground">
							{result.range && `The real error can be ${result.range}.`}
							{result.byHand < ENOUGH ? `Count ${ENOUGH} or more for a better answer.` : ''}
						</p>
					</div>
				{:else}
					<p>
						Tap a button for each {objects} that {where}. Start and stop when nobody is close. Then
						Locus compares its own count. Choose a busy time, and check again at night.
					</p>
				{/if}
				<div class="flex gap-2">
					<button class="btn btn-primary" disabled={!canStart} onclick={() => start(true)}>
						{result ? 'Count more' : 'Start'}
					</button>
					{#if result}
						<button class="btn" disabled={!canStart} onclick={() => start(false)}>
							Start over
						</button>
					{/if}
				</div>
			{/if}
		</div>
	{/if}
</Page>

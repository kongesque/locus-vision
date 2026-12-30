<script module lang="ts">
	/** Shapes from Lucide 1.97, lucide.dev. ISC License, Copyright (c) Lucide Icons and Contributors. */
	const ICONS = {
		'chart-column': [
			['path', { d: 'M3 3v16a2 2 0 0 0 2 2h16' }],
			['path', { d: 'M18 17V9' }],
			['path', { d: 'M13 17V5' }],
			['path', { d: 'M8 17v-3' }]
		],
		'chevron-left': [['path', { d: 'm15 18-6-6 6-6' }]],
		cpu: [
			['path', { d: 'M12 20v2' }],
			['path', { d: 'M12 2v2' }],
			['path', { d: 'M17 20v2' }],
			['path', { d: 'M17 2v2' }],
			['path', { d: 'M2 12h2' }],
			['path', { d: 'M2 17h2' }],
			['path', { d: 'M2 7h2' }],
			['path', { d: 'M20 12h2' }],
			['path', { d: 'M20 17h2' }],
			['path', { d: 'M20 7h2' }],
			['path', { d: 'M7 20v2' }],
			['path', { d: 'M7 2v2' }],
			['rect', { x: '4', y: '4', width: '16', height: '16', rx: '2' }],
			['rect', { x: '8', y: '8', width: '8', height: '8', rx: '1' }]
		],
		ellipsis: [
			['circle', { cx: '12', cy: '12', r: '1' }],
			['circle', { cx: '19', cy: '12', r: '1' }],
			['circle', { cx: '5', cy: '12', r: '1' }]
		],
		film: [
			['rect', { width: '18', height: '18', x: '3', y: '3', rx: '2' }],
			['path', { d: 'M7 3v18' }],
			['path', { d: 'M3 7.5h4' }],
			['path', { d: 'M3 12h18' }],
			['path', { d: 'M3 16.5h4' }],
			['path', { d: 'M17 3v18' }],
			['path', { d: 'M17 7.5h4' }],
			['path', { d: 'M17 16.5h4' }]
		],
		flame: [
			[
				'path',
				{
					d: 'M12 3q1 4 4 6.5t3 5.5a1 1 0 0 1-14 0 5 5 0 0 1 1-3 1 1 0 0 0 5 0c0-2-1.5-3-1.5-5q0-2 2.5-4'
				}
			]
		],
		maximize: [
			['path', { d: 'M8 3H5a2 2 0 0 0-2 2v3' }],
			['path', { d: 'M21 8V5a2 2 0 0 0-2-2h-3' }],
			['path', { d: 'M3 16v3a2 2 0 0 0 2 2h3' }],
			['path', { d: 'M16 21h3a2 2 0 0 0 2-2v-3' }]
		],
		menu: [
			['path', { d: 'M4 5h16' }],
			['path', { d: 'M4 12h16' }],
			['path', { d: 'M4 19h16' }]
		],
		'panel-left': [
			['rect', { width: '18', height: '18', x: '3', y: '3', rx: '2' }],
			['path', { d: 'M9 3v18' }]
		],
		plus: [
			['path', { d: 'M5 12h14' }],
			['path', { d: 'M12 5v14' }]
		],
		settings: [
			[
				'path',
				{
					d: 'M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915'
				}
			],
			['circle', { cx: '12', cy: '12', r: '3' }]
		],
		video: [
			['path', { d: 'm16 13 5.223 3.482a.5.5 0 0 0 .777-.416V7.87a.5.5 0 0 0-.752-.432L16 10.5' }],
			['rect', { x: '2', y: '6', width: '14', height: '12', rx: '2' }]
		],
		x: [
			['path', { d: 'M18 6 6 18' }],
			['path', { d: 'm6 6 12 12' }]
		]
	} satisfies Record<string, [string, Record<string, string>][]>;

	export type IconName = keyof typeof ICONS;
</script>

<script lang="ts">
	let { name }: { name: IconName } = $props();
</script>

<svg
	class="size-4 shrink-0"
	viewBox="0 0 24 24"
	fill="none"
	stroke="currentColor"
	stroke-width="1.75"
	stroke-linecap="round"
	stroke-linejoin="round"
	aria-hidden="true"
>
	{#each ICONS[name] as [tag, attributes], i (i)}
		<svelte:element this={tag} {...attributes} />
	{/each}
</svg>

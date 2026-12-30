<script lang="ts">
	interface Props {
		label: string;
		/** 0 to 100 */
		value: number;
		class?: string;
	}

	let { label, value, class: className }: Props = $props();
</script>

<div
	class={['h-1 w-full overflow-hidden rounded-full bg-border', className]}
	role="progressbar"
	aria-label={label}
	aria-valuenow={Math.round(value)}
	aria-valuemin="0"
	aria-valuemax="100"
>
	<div class="h-full bg-primary" style:width="{Math.min(value, 100)}%"></div>
</div>

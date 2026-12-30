<script lang="ts">
	import type { Zone } from '#lib/types.ts';

	interface Props {
		total: number;
		zones: Zone[];
		/** By zone ID */
		counts: Record<string, number>;
	}

	let { total, zones, counts }: Props = $props();
</script>

<section class="table-frame">
	<table class="table">
		<thead>
			<tr>
				<th>Counted objects</th>
				<th class="number text-base! font-medium! text-foreground!">{total.toLocaleString()}</th>
			</tr>
		</thead>
		<tbody>
			{#each zones as zone (zone.id)}
				<tr>
					<td class="wrap-anywhere">
						<span class="mr-2 inline-block size-2 rounded-full" style:background-color={zone.color}
						></span>
						{zone.name}
					</td>
					<td class="number">{(counts[zone.id] ?? 0).toLocaleString()}</td>
				</tr>
			{/each}
		</tbody>
	</table>
</section>

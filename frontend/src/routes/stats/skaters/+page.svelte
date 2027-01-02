<script lang="ts">
	import StatsView from '#lib/components/StatsView.svelte';
	import { SKATER_COLUMNS } from '#lib/stats.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<svelte:head><title>Skater stats · PWHL Tracker</title></svelte:head>

<StatsView
	kind="skaters"
	filters={data.filters}
	result={data.result}
	columns={SKATER_COLUMNS}
	meta={data.meta}
/>

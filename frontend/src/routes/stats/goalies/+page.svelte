<script lang="ts">
	import StatsView from '#lib/components/StatsView.svelte';
	import { GOALIE_COLUMNS } from '#lib/stats.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<svelte:head><title>Goalie stats · PWHL Tracker</title></svelte:head>

<StatsView
	kind="goalies"
	filters={data.filters}
	result={data.result}
	columns={GOALIE_COLUMNS}
	meta={data.meta}
/>

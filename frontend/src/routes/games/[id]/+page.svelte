<script lang="ts">
	import BoxScoreView from '#lib/components/BoxScoreView.svelte';
	import GameHeader from '#lib/components/GameHeader.svelte';
	import Gameday from '#lib/components/Gameday.svelte';
	import Message from '#lib/components/Message.svelte';
	import PreviewView from '#lib/components/PreviewView.svelte';
	import Tabs from '#lib/components/Tabs.svelte';
	import { pollWhile } from '#lib/poll.svelte.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const game = $derived(data.game);
	const tabs = $derived([
		...(data.started
			? [
					{ key: 'gameday', label: 'Gameday', href: `?tab=gameday` },
					{ key: 'box', label: 'Box Score', href: `?tab=box` }
				]
			: []),
		{ key: 'preview', label: 'Preview', href: `?tab=preview` }
	]);

	// Live games refresh every 30s; so does a game that should be starting any minute.
	pollWhile('app:game', () => {
		if (game.status === 'live') return true;
		if (game.status !== 'scheduled' || !game.start_time) return false;
		return new Date(game.start_time).getTime() - Date.now() < 30 * 60_000;
	});

	const title = $derived(`${game.away.team.code} @ ${game.home.team.code}`);
</script>

<svelte:head><title>{title} · PWHL Tracker</title></svelte:head>

<GameHeader {game} box={data.box} />

<div class="wrap body">
	<Tabs items={tabs} active={data.tab} />
	<div class="content">
		{#if data.tab === 'gameday'}
			{#if data.live}
				<Gameday live={data.live} events={data.events} />
			{:else}
				<Message>Play-by-play isn't available for this game yet.</Message>
			{/if}
		{:else if data.tab === 'box'}
			{#if data.box}
				<BoxScoreView {game} box={data.box} />
			{:else}
				<Message>The box score isn't available yet.</Message>
			{/if}
		{:else}
			<PreviewView {game} preview={data.preview} />
		{/if}
	</div>
</div>

<style>
	.body {
		padding-top: 8px;
	}
	.content {
		padding-top: 16px;
	}
</style>

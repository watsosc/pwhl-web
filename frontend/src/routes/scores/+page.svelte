<script lang="ts">
	import DateStrip from '#lib/components/DateStrip.svelte';
	import GameCard from '#lib/components/GameCard.svelte';
	import Message from '#lib/components/Message.svelte';
	import { formatDay } from '#lib/format.ts';
	import { pollWhile } from '#lib/poll.svelte.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const gameDays = $derived(new Set(data.calendar.map((d) => d.date)));
	const games = $derived(data.scores.games);
	const anyLive = $derived(games.some((g) => g.status === 'live'));
	// Keep polling while games are live or about to start (within 30 minutes).
	const soon = $derived(
		games.some(
			(g) =>
				g.status === 'scheduled' &&
				g.start_time !== null &&
				new Date(g.start_time).getTime() - Date.now() < 30 * 60_000
		)
	);
	pollWhile('app:scores', () => anyLive || soon);

	// When the selected day has no games, point at the nearest days that do.
	const nextDay = $derived(data.calendar.find((d) => d.date > data.date)?.date);
	const prevDay = $derived(data.calendar.findLast((d) => d.date < data.date)?.date);
</script>

<svelte:head><title>Scores · PWHL Tracker</title></svelte:head>

<section class="top">
	<div class="wrap">
		<div class="titles">
			<h1 class="page-title">Scores</h1>
			<a class="other" href="/schedule">Schedule</a>
		</div>
		<DateStrip selected={data.date} {gameDays} />
	</div>
</section>

<div class="wrap body">
	<h2 class="day">
		{formatDay(data.date)}
		{#if anyLive}<span class="live-badge"><span class="live-dot"></span>Live</span>{/if}
	</h2>

	{#if games.length}
		<div class="grid">
			{#each games as game (game.id)}
				<GameCard {game} />
			{/each}
		</div>
	{:else}
		<Message>
			<p>No games scheduled for {formatDay(data.date)}.</p>
			<p>
				{#if prevDay}<a href="/scores?date={prevDay}">‹ {formatDay(prevDay, 'short')}</a>{/if}
				{#if prevDay && nextDay}&nbsp;·&nbsp;{/if}
				{#if nextDay}<a href="/scores?date={nextDay}">{formatDay(nextDay, 'short')} ›</a>{/if}
			</p>
		</Message>
	{/if}
</div>

<style>
	.top {
		background: var(--card);
		border-bottom: 1px solid var(--line);
		padding-bottom: 12px;
	}
	.titles {
		display: flex;
		align-items: baseline;
		gap: 20px;
	}
	.other {
		font-size: 34px;
		font-weight: 800;
		color: var(--text-3);
	}
	.other:hover {
		color: var(--text-2);
		text-decoration: none;
	}
	.body {
		padding-top: 20px;
	}
	.day {
		font-size: 18px;
		margin-bottom: 14px;
		display: flex;
		align-items: center;
		gap: 12px;
	}
	.live-badge {
		font-size: 12px;
		text-transform: uppercase;
		color: var(--live);
		display: inline-flex;
		align-items: center;
	}
	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
		gap: 16px;
	}
	@media (max-width: 720px) {
		.other {
			font-size: 26px;
		}
	}
</style>

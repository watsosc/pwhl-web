<script lang="ts">
	import { goto } from '$app/navigation';
	import Message from '#lib/components/Message.svelte';
	import TeamLogo from '#lib/components/TeamLogo.svelte';
	import { formatDay, gameStatusLine } from '#lib/format.ts';
	import type { Game } from '#lib/types.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const teams = $derived(data.meta?.teams ?? []);
	const selectedTeam = $derived(teams.find((t) => String(t.id) === data.filters.team));

	function update(key: string, value: string) {
		const params = new URLSearchParams({ ...data.filters, [key]: value });
		if (key === 'team' && !value) params.delete('home_away');
		for (const [k, v] of [...params])
			if (!v || (k === 'status' && v === 'upcoming')) params.delete(k);
		void goto(`/schedule${params.size ? `?${params}` : ''}`);
	}

	const gameCount = $derived(data.schedule.days.reduce((n, d) => n + d.games.length, 0));
	const result = (g: Game) =>
		g.status === 'final' || g.status === 'live'
			? `${g.away.team.code} ${g.away.score} - ${g.home.team.code} ${g.home.score}`
			: '';
</script>

<svelte:head><title>Schedule · PWHL Tracker</title></svelte:head>

<section class="top">
	<div class="wrap">
		<div class="titles">
			<a class="other" href="/scores">Scores</a>
			<h1 class="page-title">Schedule</h1>
		</div>
		<div class="filters">
			<label>
				<span class="visually-hidden">Team</span>
				<select
					class="select"
					value={data.filters.team}
					onchange={(e) => update('team', e.currentTarget.value)}
				>
					<option value="">All teams</option>
					{#each teams as t (t.id)}<option value={String(t.id)}>{t.name}</option>{/each}
				</select>
			</label>
			{#if data.filters.team}
				<label>
					<span class="visually-hidden">Home or away</span>
					<select
						class="select"
						value={data.filters.home_away}
						onchange={(e) => update('home_away', e.currentTarget.value)}
					>
						<option value="">Home &amp; away</option>
						<option value="home">Home</option>
						<option value="away">Away</option>
					</select>
				</label>
			{/if}
			<label>
				<span class="visually-hidden">Games</span>
				<select
					class="select"
					value={data.filters.status}
					onchange={(e) => update('status', e.currentTarget.value)}
				>
					<option value="upcoming">Upcoming</option>
					<option value="final">Completed</option>
					<option value="all">Full season</option>
				</select>
			</label>
			<span class="muted count">{gameCount} games</span>
		</div>
	</div>
</section>

<div class="wrap body">
	{#each data.schedule.days as day (day.date)}
		<section class="day">
			<h2>{day.date === 'TBD' ? 'Date TBD' : formatDay(day.date)}</h2>
			<div class="card">
				{#each day.games as g (g.id)}
					<div class="row">
						<div class="matchup">
							<a class="team" href="/schedule?team={g.away.team.id}">
								<TeamLogo team={g.away.team} size={24} />{g.away.team.code}
							</a>
							<span class="at">@</span>
							<a class="team" href="/schedule?team={g.home.team.id}">
								<TeamLogo team={g.home.team} size={24} />{g.home.team.code}
							</a>
						</div>
						<div class={['time', { live: g.status === 'live' }]}>
							{#if g.status === 'live'}<span class="live-dot"></span>{/if}
							{result(g) || gameStatusLine(g)}
							{#if g.status === 'final'}<span class="muted small">{gameStatusLine(g)}</span>{/if}
						</div>
						<div class="venue muted">{g.venue ?? ''}</div>
						<div class="tv muted">{g.broadcasters.join(', ')}</div>
						<a class="link" href="/games/{g.id}">
							{g.status === 'scheduled' ? 'Preview' : g.status === 'live' ? 'Gameday' : 'Box'}
						</a>
					</div>
				{/each}
			</div>
		</section>
	{:else}
		<Message>
			No {data.filters.status === 'final'
				? 'completed'
				: data.filters.status === 'upcoming'
					? 'upcoming'
					: ''} games{selectedTeam ? ` for ${selectedTeam.name}` : ''}.
		</Message>
	{/each}
</div>

<style>
	.top {
		background: var(--card);
		border-bottom: 1px solid var(--line);
		padding-bottom: 16px;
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
	.filters {
		display: flex;
		gap: 10px;
		flex-wrap: wrap;
		align-items: center;
		padding-top: 8px;
	}
	.count {
		font-size: 13px;
	}
	.body {
		padding-top: 20px;
		display: grid;
		gap: 22px;
	}
	.day h2 {
		font-size: 16px;
		margin-bottom: 10px;
	}
	.row {
		display: grid;
		grid-template-columns: 220px 200px 1fr 160px 80px;
		gap: 12px;
		align-items: center;
		padding: 14px 16px;
		border-bottom: 1px solid var(--line-2);
		font-size: 14px;
	}
	.row:last-child {
		border-bottom: none;
	}
	.matchup {
		display: flex;
		align-items: center;
		gap: 10px;
	}
	.team {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		color: var(--text);
		font-weight: 700;
	}
	.at {
		color: var(--text-2);
		font-size: 12px;
	}
	.time {
		font-weight: 600;
		display: flex;
		align-items: center;
		gap: 6px;
	}
	.time.live {
		color: var(--live);
	}
	.small {
		font-size: 12px;
		font-weight: 400;
	}
	.venue,
	.tv {
		font-size: 13px;
	}
	.link {
		font-weight: 700;
		text-align: right;
	}
	@media (max-width: 900px) {
		.row {
			grid-template-columns: 1fr auto;
		}
		.venue,
		.tv {
			grid-column: 1;
		}
		.link {
			grid-row: 1;
			grid-column: 2;
		}
	}
	@media (max-width: 720px) {
		.other {
			font-size: 26px;
		}
	}
</style>

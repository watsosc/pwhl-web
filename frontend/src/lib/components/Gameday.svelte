<script lang="ts">
	import Rink from './Rink.svelte';
	import TeamLogo from './TeamLogo.svelte';
	import { clock, periodLabel, shortName } from '#lib/format.ts';
	import { describe, EVENT_LABELS } from '#lib/plays.ts';
	import type { LiveView, PlayEvent } from '#lib/types.ts';

	let { live, events }: { live: LiveView; events: PlayEvent[] } = $props();

	const game = $derived(live.game);
	const teamsById = $derived(new Map([game.home.team, game.away.team].map((t) => [t.id, t])));
	const isLive = $derived(game.status === 'live');

	// Rink filters
	const TYPES = ['shot', 'goal', 'blocked_shot', 'hit', 'faceoff'] as const;
	let shown = $state<Record<string, boolean>>({
		shot: true,
		goal: true,
		blocked_shot: false,
		hit: false,
		faceoff: false
	});
	let period = $state<'all' | number>('all');
	const periods = $derived([
		...new Set(events.map((e) => e.period).filter((p) => p !== null))
	] as number[]);
	// The feed logs a goal as both a shot (is_goal) and a goal; draw it once.
	const onRink = $derived(
		events.filter(
			(e) =>
				shown[e.type] &&
				(period === 'all' || e.period === period) &&
				!(e.type === 'shot' && e.details.is_goal && shown.goal)
		)
	);
	const counts = $derived(
		Object.fromEntries(
			TYPES.map((t) => [
				t,
				events.filter((e) => e.type === t && (period === 'all' || e.period === period)).length
			])
		)
	);

	// Play feed: newest first, faceoffs hidden by default (they're noise in a feed).
	let feedFaceoffs = $state(false);
	const feed = $derived([...events].reverse().filter((e) => feedFaceoffs || e.type !== 'faceoff'));

	const ppTeam = $derived(live.power_play_team_id ? teamsById.get(live.power_play_team_id) : null);
</script>

<div class="gameday">
	<section class="card situation">
		<div class="row">
			<div class="strength">
				{#if isLive}
					<span class="badge">
						{game.away.team.code}
						{live.away_skaters} v {live.home_skaters}
						{game.home.team.code}
					</span>
					{#if ppTeam}<span class="pp">Power play · {ppTeam.code}</span>
					{:else}<span class="muted">Even strength</span>{/if}
				{:else}
					<span class="muted">
						{game.status === 'final' ? 'Game over · replaying all events' : 'Game not started'}
					</span>
				{/if}
			</div>
			{#if live.shots}
				<div class="shots">
					<span>SOG</span>
					<b>{game.away.team.code} {live.shots.away}</b>
					<b>{game.home.team.code} {live.shots.home}</b>
				</div>
			{/if}
		</div>
		{#if isLive && (live.empty_net.home || live.empty_net.away)}
			<div class="alert">
				Empty net:
				{[live.empty_net.away && game.away.team.code, live.empty_net.home && game.home.team.code]
					.filter(Boolean)
					.join(', ')}
			</div>
		{/if}
		{#if isLive && live.active_penalties.length}
			<ul class="box">
				{#each live.active_penalties as p (`${p.team_id}-${p.period}-${p.period_seconds}-${p.player_id}`)}
					<li>
						<TeamLogo team={teamsById.get(p.team_id) ?? null} size={18} />
						<span>
							{p.player ? shortName(p.player) : 'Bench'} · {p.description} ({p.minutes} min)
						</span>
						<b class="num">{clock(p.remaining_seconds)}</b>
					</li>
				{/each}
			</ul>
		{/if}
	</section>

	<div class="cols">
		<section class="card rink-card">
			<div class="filters">
				<div class="toggles">
					{#each TYPES as t (t)}
						<label>
							<input type="checkbox" bind:checked={shown[t]} />
							{EVENT_LABELS[t]}s <span class="muted">{counts[t]}</span>
						</label>
					{/each}
				</div>
				<select class="select" bind:value={period} aria-label="Period">
					<option value="all">All periods</option>
					{#each periods as p (p)}<option value={p}>{periodLabel(p)}</option>{/each}
				</select>
			</div>
			<Rink
				events={onRink}
				home={game.home.team}
				away={game.away.team}
				highlightKey={isLive ? (live.last_shot?.key ?? null) : null}
			/>
			{#if live.last_shot}
				<p class="last muted">
					Last shot: {periodLabel(live.last_shot.period)}
					{clock(live.last_shot.period_seconds)} · {describe(live.last_shot)}
				</p>
			{/if}
		</section>

		<section class="card plays">
			<header>
				<h2>Play-by-play</h2>
				<label class="muted"><input type="checkbox" bind:checked={feedFaceoffs} /> Faceoffs</label>
			</header>
			{#if feed.length}
				<ol>
					{#each feed as e (e.key)}
						<li class={['play', e.type]}>
							<span class="when">
								{e.period_label === 'SO'
									? 'SO'
									: `${periodLabel(e.period)} ${clock(e.period_seconds)}`}
							</span>
							<TeamLogo team={e.team_id ? (teamsById.get(e.team_id) ?? null) : null} size={18} />
							<span class="what"><b>{EVENT_LABELS[e.type] ?? e.type}</b> {describe(e)}</span>
						</li>
					{/each}
				</ol>
			{:else}
				<p class="muted empty">No plays yet.</p>
			{/if}
		</section>
	</div>
</div>

<style>
	.gameday {
		display: grid;
		gap: 16px;
	}
	.situation {
		padding: 12px 16px;
		display: grid;
		gap: 10px;
	}
	.row {
		display: flex;
		justify-content: space-between;
		align-items: center;
		gap: 12px;
		flex-wrap: wrap;
	}
	.strength {
		display: flex;
		align-items: center;
		gap: 10px;
	}
	.badge {
		background: var(--navy);
		color: #fff;
		font-weight: 800;
		border-radius: var(--radius);
		padding: 4px 10px;
		font-variant-numeric: tabular-nums;
	}
	.pp {
		color: var(--red);
		font-weight: 700;
	}
	.shots {
		display: flex;
		gap: 12px;
		font-size: 14px;
		align-items: baseline;
	}
	.shots span {
		font-size: 11px;
		font-weight: 700;
		color: var(--text-2);
	}
	.alert {
		background: #fff4f4;
		color: var(--red);
		font-weight: 700;
		padding: 6px 10px;
		border-radius: var(--radius);
	}
	.box {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		gap: 6px;
		font-size: 14px;
	}
	.box li {
		display: flex;
		align-items: center;
		gap: 8px;
	}
	.box li span {
		flex: 1;
	}
	.cols {
		display: grid;
		grid-template-columns: minmax(0, 1.6fr) minmax(300px, 1fr);
		gap: 16px;
		align-items: start;
	}
	.rink-card {
		padding: 12px 16px 16px;
	}
	.filters {
		display: flex;
		justify-content: space-between;
		gap: 12px;
		flex-wrap: wrap;
		margin-bottom: 10px;
		font-size: 13px;
	}
	.toggles {
		display: flex;
		gap: 14px;
		flex-wrap: wrap;
		align-items: center;
	}
	.toggles label {
		display: inline-flex;
		gap: 4px;
		align-items: center;
		cursor: pointer;
	}
	.last {
		font-size: 13px;
		margin: 10px 0 0;
	}
	.plays {
		max-height: 640px;
		display: flex;
		flex-direction: column;
	}
	.plays header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		padding: 12px 16px;
		border-bottom: 1px solid var(--line);
	}
	.plays h2 {
		font-size: 16px;
	}
	.plays header label {
		font-size: 13px;
	}
	ol {
		list-style: none;
		margin: 0;
		padding: 0;
		overflow-y: auto;
	}
	.play {
		display: grid;
		grid-template-columns: 64px 18px 1fr;
		gap: 8px;
		align-items: start;
		padding: 8px 16px;
		border-bottom: 1px solid var(--line-2);
		font-size: 13px;
	}
	.play.goal {
		background: #fff8e6;
	}
	.play.penalty {
		background: #fafafa;
	}
	.when {
		color: var(--text-2);
		font-variant-numeric: tabular-nums;
		white-space: nowrap;
	}
	.what b {
		margin-right: 4px;
	}
	.empty {
		padding: 16px;
	}
	@media (max-width: 960px) {
		.cols {
			grid-template-columns: minmax(0, 1fr);
		}
		.plays {
			max-height: 480px;
		}
	}
</style>

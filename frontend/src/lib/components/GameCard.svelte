<script lang="ts">
	import TeamLogo from './TeamLogo.svelte';
	import { gameStatusLine, periodLabel, clock, shortName, startTime } from '#lib/format.ts';
	import type { GameSide, ScoreCard } from '#lib/types.ts';

	let { game }: { game: ScoreCard } = $props();

	const started = $derived(game.status === 'live' || game.status === 'final');
	const winner = $derived.by(() => {
		if (game.status !== 'final' || game.home.score === null || game.away.score === null)
			return null;
		return game.home.score > game.away.score ? 'home' : 'away';
	});
	const decisions = $derived(game.goalie_decisions ?? []);
	const winGoalie = $derived(decisions.find((d) => d.decision === 'W'));
	const lossGoalie = $derived(decisions.find((d) => d.decision !== 'W'));
	const href = $derived(`/games/${game.id}`);

	function summary(): string {
		if (game.status !== 'final' || !winner) return '';
		const w = game[winner];
		const l = game[winner === 'home' ? 'away' : 'home'];
		return `${w.team.code} wins ${w.score}-${l.score}`;
	}
</script>

{#snippet teamRow(side: GameSide, key: 'home' | 'away')}
	<div class={['team', { loser: winner && winner !== key }]}>
		<TeamLogo team={side.team} size={26} />
		<span class="name">
			<a href="/schedule?team={side.team.id}">{side.team.nickname ?? side.team.name}</a>
			{#if side.record}<span class="record">{side.record.display}</span>{/if}
		</span>
		{#if started}
			<span class="score">{side.score ?? 0}</span>
			{#if game.shots}<span class="sog">{game.shots[key]}</span>{/if}
		{/if}
	</div>
{/snippet}

<article class={['card game-card', { live: game.status === 'live' }]}>
	<header>
		<span class={['status', { 'is-live': game.status === 'live' }]}>
			{#if game.status === 'live'}<span class="live-dot"></span>{/if}
			{gameStatusLine(game)}
		</span>
		<span class="summary">{summary()}</span>
	</header>

	<div class="teams">
		{#if started && game.shots}
			<div class="cols"><span>G</span><span>SOG</span></div>
		{/if}
		{@render teamRow(game.away, 'away')}
		{@render teamRow(game.home, 'home')}
	</div>

	<div class="detail">
		{#if game.status === 'final' && (winGoalie || lossGoalie)}
			<div class="decisions">
				{#each [winGoalie, lossGoalie] as g (g?.player_id)}
					{#if g}
						<div>
							<strong>{g.decision === 'W' ? 'W' : g.decision}:</strong>
							<a href="/players/{g.player_id}">{g.last_name}</a>
							<span class="muted">{g.saves} SV / {g.shots_against} SA</span>
						</div>
					{/if}
				{/each}
			</div>
		{:else if game.status === 'live' && game.last_goal}
			<div class="last-goal">
				<span class="muted">Last goal</span>
				<a href="/players/{game.last_goal.scorer.id}">{shortName(game.last_goal.scorer)}</a>
				<span class="muted">
					{periodLabel(game.last_goal.period)}
					{clock(game.last_goal.period_seconds)}{game.last_goal.power_play ? ' · PPG' : ''}
				</span>
			</div>
		{:else if game.status === 'scheduled'}
			<div class="pregame">
				<div>{startTime(game.start_time, game.time_tbd)}</div>
				{#if game.broadcasters.length}<div class="muted">{game.broadcasters.join(', ')}</div>{/if}
				{#if game.venue}<div class="muted venue">{game.venue}</div>{/if}
			</div>
		{/if}
		{#if game.status === 'final' && game.three_stars?.length}
			<div class="stars muted">
				★ {game.three_stars.map((s) => s.last_name).join(', ')}
			</div>
		{/if}
	</div>

	<footer>
		{#if game.status === 'live'}
			<a href="{href}?tab=gameday">Gameday</a>
			<a href="{href}?tab=box">Box</a>
		{:else if game.status === 'final'}
			<a href="{href}?tab=box">Box</a>
			<a href="{href}?tab=gameday">Recap</a>
		{:else}
			<a href="{href}?tab=preview">Preview</a>
		{/if}
	</footer>
</article>

<style>
	.game-card {
		display: flex;
		flex-direction: column;
		font-size: 14px;
	}
	.game-card.live {
		box-shadow:
			0 0 0 1px rgb(188 0 34 / 0.25),
			var(--shadow);
	}
	header {
		display: flex;
		justify-content: space-between;
		gap: 8px;
		padding: 10px 14px 8px;
		border-bottom: 1px solid var(--line-2);
		font-size: 12px;
		font-weight: 700;
		text-transform: uppercase;
	}
	.status {
		color: var(--text);
	}
	.status.is-live {
		color: var(--live);
	}
	.summary {
		color: var(--text-2);
	}
	.teams {
		padding: 8px 14px 4px;
	}
	.cols {
		display: flex;
		justify-content: flex-end;
		gap: 0;
		font-size: 11px;
		font-weight: 700;
		color: var(--text-2);
	}
	.cols span {
		width: 38px;
		text-align: right;
	}
	.team {
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 6px 0;
	}
	.name {
		flex: 1;
		min-width: 0;
		display: flex;
		align-items: baseline;
		gap: 6px;
	}
	.name a {
		color: var(--text);
		font-weight: 700;
		font-size: 16px;
	}
	.record {
		font-size: 12px;
		color: var(--text-2);
	}
	.score,
	.sog {
		width: 38px;
		text-align: right;
		font-variant-numeric: tabular-nums;
	}
	.score {
		font-size: 20px;
		font-weight: 800;
	}
	.sog {
		color: var(--text-2);
	}
	.loser .name a,
	.loser .score {
		color: var(--text-2);
		font-weight: 600;
	}
	.detail {
		flex: 1;
		margin: 0 14px;
		padding: 10px 0;
		border-top: 1px solid var(--line-2);
		display: grid;
		gap: 6px;
		font-size: 13px;
	}
	.decisions {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 8px;
	}
	.decisions a,
	.last-goal a {
		color: var(--text);
		font-weight: 600;
	}
	.decisions .muted {
		display: block;
		font-size: 12px;
	}
	.venue {
		font-size: 12px;
	}
	.stars {
		font-size: 12px;
	}
	footer {
		display: flex;
		justify-content: space-around;
		padding: 10px 14px;
		border-top: 1px solid var(--line-2);
		font-weight: 700;
		font-size: 14px;
	}
</style>

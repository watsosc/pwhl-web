<script lang="ts">
	import TeamLogo from './TeamLogo.svelte';
	import { formatDay, gameStatusLine, isoDate } from '#lib/format.ts';
	import type { BoxScore, Game } from '#lib/types.ts';

	let { game, box = null }: { game: Game; box?: BoxScore | null } = $props();

	const started = $derived(game.status === 'live' || game.status === 'final');
	const day = $derived(game.start_time ? isoDate(new Date(game.start_time)) : null);
	const shootout = $derived(box?.has_shootout ?? false);
</script>

<section class="game-header">
	<div class="wrap">
		<div class="meta">
			{#if day}<a href="/scores?date={day}">‹ Scores for {formatDay(day, 'short')}</a>{/if}
			{#if game.venue}<span>{game.venue}</span>{/if}
		</div>
		<div class="scoreboard">
			<a class="side away" href="/schedule?team={game.away.team.id}">
				<TeamLogo team={game.away.team} size={56} />
				<span class="who">
					<span class="city">{game.away.team.city}</span>
					<span class="nick">{game.away.team.nickname}</span>
					{#if game.away.record}<span class="rec">{game.away.record.display}</span>{/if}
				</span>
			</a>
			<div class="middle">
				{#if started}<span class="score">{game.away.score ?? 0}</span>{/if}
				<span class={['status', { live: game.status === 'live' }]}>
					{#if game.status === 'live'}<span class="live-dot"></span>{/if}{gameStatusLine(game)}
				</span>
				{#if started}<span class="score">{game.home.score ?? 0}</span>{/if}
			</div>
			<a class="side home" href="/schedule?team={game.home.team.id}">
				<span class="who">
					<span class="city">{game.home.team.city}</span>
					<span class="nick">{game.home.team.nickname}</span>
					{#if game.home.record}<span class="rec">{game.home.record.display}</span>{/if}
				</span>
				<TeamLogo team={game.home.team} size={56} />
			</a>
		</div>

		{#if box && box.periods.length}
			<div class="table-scroll linescore">
				<table class="data">
					<thead>
						<tr>
							<th class="left">Team</th>
							{#each box.periods as p (p.period)}<th>{p.label.replace('1st OT', 'OT')}</th>{/each}
							{#if shootout}<th>SO</th>{/if}
							<th>T</th>
							<th>SOG</th>
						</tr>
					</thead>
					<tbody>
						{#each [{ key: 'away', team: game.away.team, tb: box.away }, { key: 'home', team: game.home.team, tb: box.home }] as row (row.key)}
							<tr>
								<td class="left">
									<span class="lt"><TeamLogo team={row.team} size={18} />{row.team.code}</span>
								</td>
								{#each box.periods as p (p.period)}
									<td>{row.key === 'home' ? p.home_goals : p.away_goals}</td>
								{/each}
								{#if shootout}<td>
										{(row.key === 'home' ? game.home.score : game.away.score) !== row.tb.goals
											? 1
											: 0}
									</td>{/if}
								<td class="t">{row.key === 'home' ? game.home.score : game.away.score}</td>
								<td>{row.tb.shots}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		{/if}
	</div>
</section>

<style>
	.game-header {
		background: var(--card);
		border-bottom: 1px solid var(--line);
		padding: 12px 0 16px;
	}
	.meta {
		display: flex;
		justify-content: space-between;
		gap: 12px;
		font-size: 13px;
		color: var(--text-2);
	}
	.scoreboard {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
		align-items: center;
		gap: 16px;
		padding: 16px 0;
	}
	.side {
		display: flex;
		align-items: center;
		gap: 14px;
		color: var(--text);
		text-decoration: none;
	}
	.side.home {
		justify-content: flex-end;
		text-align: right;
	}
	.who {
		display: flex;
		flex-direction: column;
	}
	.city {
		font-size: 13px;
		color: var(--text-2);
	}
	.nick {
		font-size: 24px;
		font-weight: 800;
	}
	.rec {
		font-size: 12px;
		color: var(--text-2);
	}
	.middle {
		display: flex;
		align-items: center;
		gap: 24px;
	}
	.score {
		font-size: 44px;
		font-weight: 800;
		font-variant-numeric: tabular-nums;
	}
	.status {
		font-size: 13px;
		font-weight: 700;
		text-transform: uppercase;
		text-align: center;
		min-width: 110px;
	}
	.status.live {
		color: var(--live);
	}
	.linescore {
		max-width: 560px;
		margin: 0 auto;
	}
	.lt {
		display: inline-flex;
		gap: 8px;
		align-items: center;
		font-weight: 700;
	}
	td.t {
		font-weight: 800;
	}
	@media (max-width: 720px) {
		.nick {
			font-size: 17px;
		}
		.city,
		.rec {
			display: none;
		}
		.score {
			font-size: 32px;
		}
		.middle {
			gap: 10px;
		}
		.status {
			min-width: 70px;
		}
		.scoreboard {
			gap: 8px;
		}
		.side {
			gap: 6px;
			min-width: 0;
		}
		.side :global(img) {
			width: 34px;
			height: 34px;
		}
		.nick {
			overflow: hidden;
			text-overflow: ellipsis;
		}
	}
</style>

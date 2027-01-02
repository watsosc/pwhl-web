<script lang="ts">
	import TeamLogo from './TeamLogo.svelte';
	import { clock, pct3, periodLabel, playerName, signed } from '#lib/format.ts';
	import type { BoxScore, Game, TeamBox } from '#lib/types.ts';

	let { game, box }: { game: Game; box: BoxScore } = $props();

	const teams = $derived([
		{ key: 'away' as const, team: game.away.team, tb: box.away },
		{ key: 'home' as const, team: game.home.team, tb: box.home }
	]);
	const teamById = $derived(new Map(teams.map((t) => [t.team.id, t.team])));
	const periods = $derived(
		[...new Set([...box.goals, ...box.penalties].map((x) => x.period))].sort((a, b) => a - b)
	);

	const foPct = (tb: TeamBox) =>
		tb.faceoff_attempts ? `${((100 * tb.faceoff_wins) / tb.faceoff_attempts).toFixed(1)}%` : '-';
	const stats: { label: string; value: (tb: TeamBox) => string | number }[] = [
		{ label: 'Shots on goal', value: (tb) => tb.shots },
		{ label: 'Power play', value: (tb) => `${tb.power_play_goals}/${tb.power_play_opportunities}` },
		{ label: 'Penalty minutes', value: (tb) => tb.penalty_minutes ?? '-' },
		{ label: 'Faceoffs won', value: foPct },
		{ label: 'Hits', value: (tb) => tb.hits },
		{ label: 'Blocked shots', value: (tb) => tb.skaters.reduce((n, s) => n + s.blocked_shots, 0) }
	];
	const svPct = (sv: number, sa: number) => (sa ? pct3(sv / sa) : '-');
</script>

<div class="box-score">
	<section class="card">
		<h2>Team stats</h2>
		<div class="table-scroll">
			<table class="data compare">
				<thead>
					<tr>
						<th class="left"></th>
						{#each teams as t (t.key)}<th>
								<span class="th-team"><TeamLogo team={t.team} size={18} />{t.team.code}</span>
							</th>{/each}
					</tr>
				</thead>
				<tbody>
					{#each stats as s (s.label)}
						<tr>
							<td class="left">{s.label}</td>
							{#each teams as t (t.key)}<td>{s.value(t.tb)}</td>{/each}
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	</section>

	<section class="card">
		<h2>Scoring summary</h2>
		{#each periods as p (p)}
			{const goals = $derived(box.goals.filter((g) => g.period === p))}
			<h3>{periodLabel(p)} period</h3>
			{#if goals.length}
				<ul class="events">
					{#each goals as g (g.id ?? `${g.period}-${g.period_seconds}`)}
						<li>
							<span class="when">{clock(g.period_seconds)}</span>
							<TeamLogo team={teamById.get(g.team_id) ?? null} size={20} />
							<span>
								<a href="/players/{g.scorer.id}"><b>{playerName(g.scorer)}</b></a>
								{#if g.assists.length}
									<span class="muted">
										({#each g.assists as a, i (a.id)}{i ? ', ' : ''}<a href="/players/{a.id}">
												{playerName(a)}
											</a>{/each})
									</span>
								{:else}<span class="muted">(unassisted)</span>{/if}
								{#each [g.power_play && 'PPG', g.short_handed && 'SHG', g.empty_net && 'EN', g.penalty_shot && 'PS', g.game_winning && 'GWG'].filter(Boolean) as flag (flag)}
									<span class="flag">{flag}</span>
								{/each}
							</span>
						</li>
					{/each}
				</ul>
			{:else}<p class="muted none">No scoring</p>{/if}
		{:else}<p class="muted none">No goals.</p>{/each}
		{#if box.has_shootout}<p class="muted none">Decided in a shootout.</p>{/if}
	</section>

	<section class="card">
		<h2>Penalties</h2>
		{#each periods as p (p)}
			{const pens = $derived(box.penalties.filter((x) => x.period === p))}
			{#if pens.length}
				<h3>{periodLabel(p)} period</h3>
				<ul class="events">
					{#each pens as x (x.id ?? `${x.period}-${x.period_seconds}-${x.team_id}`)}
						<li>
							<span class="when">{clock(x.period_seconds)}</span>
							<TeamLogo team={teamById.get(x.team_id) ?? null} size={20} />
							<span>
								{#if x.player}<a href="/players/{x.player.id}">
										{playerName(x.player)}
									</a>{:else}Bench{/if}
								<span class="muted">· {x.description} ({x.minutes} min)</span>
							</span>
						</li>
					{/each}
				</ul>
			{/if}
		{:else}<p class="muted none">No penalties.</p>{/each}
	</section>

	{#each teams as t (t.key)}
		<section class="card">
			<h2 class="team-h"><TeamLogo team={t.team} size={24} />{t.team.name}</h2>
			<div class="table-scroll">
				<table class="data">
					<thead>
						<tr>
							<th class="left">Skaters</th>
							<th>Pos</th><th>G</th><th>A</th><th>P</th><th>+/-</th><th>PIM</th><th>SOG</th><th>
								HIT
							</th><th>BLK</th><th>FO</th><th>TOI</th>
						</tr>
					</thead>
					<tbody>
						{#each t.tb.skaters as s (s.player.id)}
							<tr>
								<td class="left">
									<span class="jersey">{s.player.jersey ?? ''}</span><a
										href="/players/{s.player.id}"
									>
										{playerName(s.player)}
									</a>
								</td>
								<td>{s.player.position ?? ''}</td>
								<td>{s.goals}</td><td>{s.assists}</td><td>{s.points}</td><td>
									{signed(s.plus_minus)}
								</td>
								<td>{s.penalty_minutes}</td><td>{s.shots}</td><td>{s.hits}</td><td>
									{s.blocked_shots}
								</td>
								<td>
									{s.faceoff_attempts
										? `${s.faceoff_wins}-${s.faceoff_attempts - s.faceoff_wins}`
										: '-'}
								</td>
								<td>{clock(s.toi_seconds) || '-'}</td>
							</tr>
						{/each}
					</tbody>
				</table>
				<table class="data goalies">
					<thead>
						<tr>
							<th class="left">Goalies</th><th>Dec</th><th>SA</th><th>GA</th><th>SV</th><th>
								SV%
							</th><th>TOI</th>
						</tr>
					</thead>
					<tbody>
						{#each t.tb.goalies.filter((g) => g.toi_seconds) as g (g.player.id)}
							<tr>
								<td class="left">
									<span class="jersey">{g.player.jersey ?? ''}</span><a
										href="/players/{g.player.id}"
									>
										{playerName(g.player)}
									</a>
								</td>
								<td>{g.decision ?? ''}</td><td>{g.shots_against}</td><td>{g.goals_against}</td><td>
									{g.saves}
								</td>
								<td>{svPct(g.saves, g.shots_against)}</td><td>{clock(g.toi_seconds)}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
			{#if t.tb.coaches.length}
				<p class="muted coaches">
					{t.tb.coaches.map((c) => `${c.role}: ${c.firstName} ${c.lastName}`).join(' · ')}
				</p>
			{/if}
		</section>
	{/each}

	<section class="card extras">
		{#if box.three_stars.length}
			<div>
				<h2>Three stars</h2>
				<ol class="stars">
					{#each box.three_stars as s (s.id)}<li>
							<a href="/players/{s.id}">{playerName(s)}</a>
						</li>{/each}
				</ol>
			</div>
		{/if}
		<div>
			<h2>Game info</h2>
			<p class="muted">
				{#if box.venue}{box.venue}<br />{/if}
				{#if box.attendance}Attendance: {box.attendance.toLocaleString()}<br />{/if}
				{#if box.officials.length}{box.officials
						.map((o) => `${o.role}: ${o.name}`)
						.join(' · ')}{/if}
			</p>
		</div>
	</section>
</div>

<style>
	.box-score {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 16px;
		align-items: start;
	}
	.card {
		padding: 14px 16px;
	}
	.card:nth-of-type(n + 4) {
		grid-column: 1 / -1;
	}
	h2 {
		font-size: 16px;
		margin-bottom: 8px;
	}
	h3 {
		font-size: 12px;
		text-transform: uppercase;
		color: var(--text-2);
		margin: 12px 0 4px;
	}
	.compare {
		max-width: 420px;
	}
	.th-team,
	.team-h {
		display: inline-flex;
		gap: 8px;
		align-items: center;
	}
	.events {
		list-style: none;
		margin: 0;
		padding: 0;
		font-size: 14px;
	}
	.events li {
		display: grid;
		grid-template-columns: 44px 20px 1fr;
		gap: 8px;
		padding: 6px 0;
		border-bottom: 1px solid var(--line-2);
		align-items: start;
	}
	.when {
		color: var(--text-2);
		font-variant-numeric: tabular-nums;
	}
	.events a {
		color: var(--text);
	}
	.flag {
		font-size: 11px;
		font-weight: 700;
		color: var(--blue);
		margin-left: 6px;
	}
	.none {
		font-size: 14px;
		margin: 4px 0;
	}
	.jersey {
		display: inline-block;
		width: 24px;
		color: var(--text-2);
		font-size: 12px;
	}
	td.left a {
		color: var(--text);
		font-weight: 600;
	}
	.goalies {
		margin-top: 12px;
	}
	.coaches {
		font-size: 12px;
		margin: 10px 0 0;
	}
	.extras {
		display: flex;
		gap: 48px;
		flex-wrap: wrap;
	}
	.stars {
		margin: 0;
		padding-left: 20px;
		font-size: 14px;
	}
	.stars a {
		color: var(--text);
		font-weight: 600;
	}
	@media (max-width: 900px) {
		.box-score {
			grid-template-columns: minmax(0, 1fr);
		}
	}
</style>

<script lang="ts">
	// Pregame preview from the feed's gameCenterPreview payload (stored as-is by the backend).
	import TeamLogo from './TeamLogo.svelte';
	import { formatDay, isoDate, startTime } from '#lib/format.ts';
	import type { Game } from '#lib/types.ts';

	type Rec = { formattedRecord?: string; wins?: number; losses?: number };
	type PreviewPlayer = {
		info: { id: number; firstName: string; lastName: string; jerseyNumber?: number };
		stats: { goals: number; assists: number; points: number };
	};
	type PreviewTeam = {
		teamRecord?: {
			overall?: Rec;
			home?: Rec;
			visiting?: Rec;
			past_10_games?: Rec;
			streak?: string;
		};
		goalsFor?: number;
		goalsAgainst?: number;
		gamesPlayed?: number;
		penaltyMinutesPerGame?: number;
		powerPlayStats?: {
			overall?: { percentage?: number; power_play_goals?: number; power_plays?: number };
		};
		penaltyKillStats?: { overall?: { percentage?: number } };
		leadingScorers?: PreviewPlayer[];
	};
	type Meeting = {
		gameId: string;
		datePlayed: string;
		visitingCity: string;
		visitingScore: string;
		homeCity: string;
		homeScore: string;
		status: string;
	};
	type Preview = {
		homeTeam?: PreviewTeam;
		visitingTeam?: PreviewTeam;
		headToHeadRecords?: { homeTeam?: { currentYear?: Rec }; visitingTeam?: { currentYear?: Rec } };
		previousMeetings?: Meeting[];
	};

	let { game, preview }: { game: Game; preview: Preview | null } = $props();

	const away: PreviewTeam = $derived(preview?.visitingTeam ?? {});
	const home: PreviewTeam = $derived(preview?.homeTeam ?? {});
	const perGame = (t: PreviewTeam, v?: number) =>
		v !== undefined && t.gamesPlayed ? (v / t.gamesPlayed).toFixed(2) : '-';
	const pctStr = (v?: number) => (v === undefined || v === null ? '-' : `${Number(v).toFixed(1)}%`);

	const rows: { label: string; value: (t: PreviewTeam) => string }[] = [
		{ label: 'Record', value: (t) => t.teamRecord?.overall?.formattedRecord ?? '-' },
		{ label: 'Home', value: (t) => t.teamRecord?.home?.formattedRecord ?? '-' },
		{ label: 'Away', value: (t) => t.teamRecord?.visiting?.formattedRecord ?? '-' },
		{ label: 'Last 10', value: (t) => t.teamRecord?.past_10_games?.formattedRecord ?? '-' },
		{ label: 'Streak', value: (t) => t.teamRecord?.streak ?? '-' },
		{ label: 'Goals for / game', value: (t) => perGame(t, t.goalsFor) },
		{ label: 'Goals against / game', value: (t) => perGame(t, t.goalsAgainst) },
		{ label: 'Power play', value: (t) => pctStr(t.powerPlayStats?.overall?.percentage) },
		{ label: 'Penalty kill', value: (t) => pctStr(t.penaltyKillStats?.overall?.percentage) },
		{ label: 'PIM / game', value: (t) => String(t.penaltyMinutesPerGame ?? '-') }
	];
	const sides = $derived([
		{ key: 'away', team: game.away.team, data: away },
		{ key: 'home', team: game.home.team, data: home }
	]);
	const day = $derived(game.start_time ? isoDate(new Date(game.start_time)) : null);
</script>

<div class="preview">
	<section class="card info">
		<h2>Game info</h2>
		<p>
			<b>{day ? formatDay(day) : 'Date TBD'}</b> · {startTime(game.start_time, game.time_tbd)}<br />
			{#if game.venue}{game.venue}<br />{/if}
			{#if game.broadcasters.length}<span class="muted">
					Watch: {game.broadcasters.join(', ')}
				</span>{/if}
		</p>
	</section>

	{#if preview}
		<section class="card">
			<h2>Matchup</h2>
			<table class="data">
				<thead>
					<tr>
						<th class="left"></th>
						{#each sides as s (s.key)}<th>
								<span class="th"><TeamLogo team={s.team} size={20} />{s.team.code}</span>
							</th>{/each}
					</tr>
				</thead>
				<tbody>
					{#each rows as r (r.label)}
						<tr>
							<td class="left">{r.label}</td>
							{#each sides as s (s.key)}<td>{r.value(s.data)}</td>{/each}
						</tr>
					{/each}
					<tr>
						<td class="left">Head-to-head this season</td>
						<td>{preview.headToHeadRecords?.visitingTeam?.currentYear?.formattedRecord ?? '-'}</td>
						<td>{preview.headToHeadRecords?.homeTeam?.currentYear?.formattedRecord ?? '-'}</td>
					</tr>
				</tbody>
			</table>
		</section>

		<section class="card">
			<h2>Leading scorers</h2>
			<div class="leaders">
				{#each sides as s (s.key)}
					<div>
						<h3><TeamLogo team={s.team} size={20} />{s.team.name}</h3>
						<table class="data">
							<thead><tr><th class="left">Player</th><th>G</th><th>A</th><th>P</th></tr></thead>
							<tbody>
								{#each (s.data.leadingScorers ?? []).slice(0, 5) as p (p.info.id)}
									<tr>
										<td class="left">
											<a href="/players/{p.info.id}">{p.info.firstName} {p.info.lastName}</a>
										</td>
										<td>{p.stats.goals}</td><td>{p.stats.assists}</td><td>
											<b>{p.stats.points}</b>
										</td>
									</tr>
								{:else}
									<tr><td class="left muted" colspan="4">No data</td></tr>
								{/each}
							</tbody>
						</table>
					</div>
				{/each}
			</div>
		</section>

		{#if preview.previousMeetings?.length}
			<section class="card">
				<h2>Previous meetings</h2>
				<ul class="meetings">
					{#each preview.previousMeetings as m (m.gameId)}
						<li>
							<span class="muted">{formatDay(m.datePlayed, 'short')}</span>
							<a href="/games/{m.gameId}?tab=box">
								{m.visitingCity}
								{m.visitingScore} @ {m.homeCity}
								{m.homeScore}
							</a>
							<span class="muted">{m.status}</span>
						</li>
					{/each}
				</ul>
			</section>
		{/if}
	{:else}
		<section class="card">
			<p class="muted">
				The preview for this game isn't available yet. Previews are published about a week before
				each game.
			</p>
		</section>
	{/if}
</div>

<style>
	.preview {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 16px;
		align-items: start;
	}
	.card {
		padding: 14px 16px;
	}
	h2 {
		font-size: 16px;
		margin-bottom: 8px;
	}
	h3 {
		font-size: 14px;
		display: flex;
		gap: 8px;
		align-items: center;
		margin: 6px 0;
	}
	.th {
		display: inline-flex;
		gap: 6px;
		align-items: center;
	}
	.leaders {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 16px;
	}
	.leaders a {
		color: var(--text);
		font-weight: 600;
	}
	.meetings {
		list-style: none;
		margin: 0;
		padding: 0;
		font-size: 14px;
	}
	.meetings li {
		display: flex;
		gap: 12px;
		padding: 6px 0;
		border-bottom: 1px solid var(--line-2);
	}
	@media (max-width: 900px) {
		.preview,
		.leaders {
			grid-template-columns: minmax(0, 1fr);
		}
	}
</style>

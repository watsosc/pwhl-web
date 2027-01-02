<script lang="ts">
	import { goto } from '$app/navigation';
	import Message from '#lib/components/Message.svelte';
	import Tabs from '#lib/components/Tabs.svelte';
	import { age, formatDay, parseIsoDate } from '#lib/format.ts';
	import {
		bioParagraphs,
		GOALIE_GAME,
		GOALIE_SEASON,
		SKATER_GAME,
		SKATER_SEASON,
		type PCol
	} from '#lib/player.ts';
	import type { StatRow } from '#lib/types.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const bio = $derived(data.summary.bio);
	const goalie = $derived(bio.player_type === 'goalie');
	const seasonCols = $derived(goalie ? GOALIE_SEASON : SKATER_SEASON);
	const gameCols = $derived(goalie ? GOALIE_GAME : SKATER_GAME);
	const fullName = $derived(`${bio.first_name} ${bio.last_name}`);
	const winners = $derived(data.awards.filter((a) => a.result === 'winner'));

	const tabs = $derived([
		{ key: 'summary', label: 'Summary', href: '?tab=summary' },
		{ key: 'stats', label: 'Stats', href: '?tab=stats' },
		{
			key: 'awards',
			label: `Awards${winners.length ? ` (${winners.length})` : ''}`,
			href: '?tab=awards'
		}
	]);

	const facts = $derived(
		[
			bio.position,
			goalie ? bio.catches && `Catches: ${bio.catches}` : bio.shoots && `Shoots: ${bio.shoots}`,
			bio.height,
			bio.weight && `${bio.weight} lb`,
			age(bio.birth_date) !== null && `Age: ${age(bio.birth_date)}`
		].filter(Boolean) as string[]
	);
	const born = $derived(
		bio.birth_date
			? `${parseIsoDate(bio.birth_date).toLocaleDateString(undefined, { year: 'numeric', month: 'long', day: 'numeric' })}${bio.birthplace ? ` in ${bio.birthplace}` : ''}`
			: bio.birthplace
	);
	const paragraphs = $derived(bioParagraphs(bio.bio_html));
	let showBio = $state(false);

	const summaryRows = $derived(
		[
			data.summary.latest_season && {
				label: String(
					data.summary.latest_season.season_name ?? data.meta?.current_season?.name ?? 'This season'
				),
				row: data.summary.latest_season
			},
			data.summary.career.regular_season && {
				label: 'Career regular season',
				row: data.summary.career.regular_season
			},
			data.summary.career.playoffs && {
				label: 'Career playoffs',
				row: data.summary.career.playoffs
			}
		].filter(Boolean) as { label: string; row: StatRow }[]
	);
</script>

{#snippet statTable(
	cols: PCol[],
	rows: { label: string; row: StatRow; total?: boolean }[],
	first = 'Season'
)}
	<div class="table-scroll">
		<table class="data">
			<thead>
				<tr>
					<th class="left">{first}</th>
					{#each cols as c (c.label)}<th title={c.title}>{c.label}</th>{/each}
				</tr>
			</thead>
			<tbody>
				{#each rows as r, i (i)}
					<tr class={{ total: r.total }}>
						<td class="left">{r.label}</td>
						{#each cols as c (c.label)}<td>{c.value(r.row)}</td>{/each}
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
{/snippet}

{#snippet gameLog(rows: StatRow[])}
	<div class="table-scroll">
		<table class="data">
			<thead>
				<tr>
					<th class="left">Date</th>
					<th class="left">Game</th>
					{#each gameCols as c (c.label)}<th title={c.title}>{c.label}</th>{/each}
				</tr>
			</thead>
			<tbody>
				{#each rows as r (r.game_id ?? r.date_played)}
					<tr>
						<td class="left">{r.date_played ? formatDay(String(r.date_played), 'short') : ''}</td>
						<td class="left">
							{#if r.game_id}<a href="/games/{r.game_id}?tab=box">{r.game}</a>{:else}{r.game}{/if}
						</td>
						{#each gameCols as c (c.label)}<td>{c.value(r)}</td>{/each}
					</tr>
				{/each}
			</tbody>
		</table>
	</div>
{/snippet}

<svelte:head><title>{fullName} · PWHL Tracker</title></svelte:head>

<section class="hero">
	<div class="wrap hero-inner">
		{#if bio.headshot_url}
			<img class="headshot" src={bio.headshot_url} alt={fullName} width="140" height="140" />
		{/if}
		<div class="who">
			{#if bio.team_name}
				<div class="team">
					{#if bio.team_logo_url}<img
							src={bio.team_logo_url}
							alt=""
							width="22"
							height="22"
						/>{/if}{bio.team_name}
				</div>
			{/if}
			<h1>
				{fullName}{#if bio.jersey}<span class="jersey">#{bio.jersey}</span>{/if}
			</h1>
			<p class="facts">
				{#each facts as f, i (f)}{#if i}<span class="sep">|</span>{/if}{f}{/each}
			</p>
		</div>
	</div>
</section>

<div class="wrap">
	<Tabs items={tabs} active={data.tab} size="lg" />

	<div class="content">
		{#if data.tab === 'summary'}
			<div class="summary">
				<aside class="bio">
					<p><b>{fullName}</b></p>
					{#if born}<p><b>Born:</b> {born}</p>{/if}
					{#if bio.nationality}<p><b>Nationality:</b> {bio.nationality}</p>{/if}
					{#if paragraphs.length}
						{#if showBio}
							{#each paragraphs as p (p)}<p class="para">{p}</p>{/each}
						{/if}
						<button class="more" type="button" onclick={() => (showBio = !showBio)}>
							{showBio ? 'Less bio info −' : 'More bio info +'}
						</button>
					{/if}
				</aside>
				<div class="main">
					{#if summaryRows.length}
						<div class="card pad">{@render statTable(seasonCols, summaryRows, '')}</div>
					{:else}
						<Message>No stats yet.</Message>
					{/if}
					{#if data.summary.last_games.length}
						<h2>Last {data.summary.last_games.length} games</h2>
						<div class="card pad">{@render gameLog(data.summary.last_games)}</div>
					{/if}
				</div>
			</div>
		{:else if data.tab === 'stats' && data.stats}
			{const stats = $derived(data.stats)}
			<h2>Regular season</h2>
			<div class="card pad">
				{@render statTable(seasonCols, [
					...stats.career.regular_season.seasons.map((r) => ({
						label: `${r.season_name} · ${r.team_name ?? ''}`,
						row: r
					})),
					...(stats.career.regular_season.total
						? [{ label: 'Career', row: stats.career.regular_season.total, total: true }]
						: [])
				])}
			</div>
			{#if stats.career.playoffs.seasons.length}
				<h2>Playoffs</h2>
				<div class="card pad">
					{@render statTable(seasonCols, [
						...stats.career.playoffs.seasons.map((r) => ({
							label: `${r.season_name} · ${r.team_name ?? ''}`,
							row: r
						})),
						...(stats.career.playoffs.total
							? [{ label: 'Career', row: stats.career.playoffs.total, total: true }]
							: [])
					])}
				</div>
			{/if}
			<div class="log-head">
				<h2>Game log</h2>
				<select
					class="select"
					aria-label="Season"
					value={String(stats.season_id ?? '')}
					onchange={(e) => void goto(`?tab=stats&season=${e.currentTarget.value}`)}
				>
					{#each stats.available_seasons as s (s.id)}<option value={String(s.id)}>
							{s.name}
						</option>{/each}
				</select>
			</div>
			{#if stats.game_log.length}
				<div class="card pad">{@render gameLog([...stats.game_log].reverse())}</div>
			{:else}
				<Message>No games in this season.</Message>
			{/if}
		{:else if data.tab === 'awards'}
			{#if data.awards.length}
				<div class="card pad">
					<table class="data">
						<thead>
							<tr>
								<th class="left">Season</th><th class="left">Award</th><th class="left">
									Result
								</th><th class="left">Team</th>
							</tr>
						</thead>
						<tbody>
							{#each data.awards as a (`${a.award}-${a.season_label}-${a.result}`)}
								<tr>
									<td class="left">{a.season_label}</td>
									<td class="left"><b>{a.award}</b></td>
									<td class="left">{a.result === 'winner' ? 'Winner' : 'Finalist'}</td>
									<td class="left">{a.team_code ?? ''}</td>
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
				<p class="muted source">Source: thepwhl.com/en/awards</p>
			{:else}
				<Message>No league awards or finalist selections yet.</Message>
			{/if}
		{/if}
	</div>
</div>

<style>
	.hero {
		background: linear-gradient(120deg, var(--navy), var(--navy-2));
		color: #fff;
		margin-bottom: 0;
	}
	.hero-inner {
		display: flex;
		align-items: flex-end;
		gap: 24px;
		padding-top: 28px;
		padding-bottom: 24px;
	}
	.headshot {
		border-radius: 50%;
		background: #fff;
		object-fit: cover;
		border: 3px solid rgb(255 255 255 / 0.8);
	}
	.team {
		display: flex;
		align-items: center;
		gap: 8px;
		font-size: 14px;
		opacity: 0.9;
	}
	h1 {
		font-size: 40px;
		margin: 4px 0;
	}
	.jersey {
		font-weight: 700;
		opacity: 0.85;
		margin-left: 0.3em;
	}
	.facts {
		font-size: 18px;
		font-weight: 700;
		margin: 0;
	}
	.sep {
		margin: 0 8px;
		opacity: 0.5;
	}
	.content {
		padding-top: 20px;
	}
	.summary {
		display: grid;
		grid-template-columns: 300px minmax(0, 1fr);
		gap: 28px;
		align-items: start;
	}
	.bio p {
		margin: 0 0 8px;
		font-size: 14px;
	}
	.bio .para {
		color: var(--text-2);
	}
	.more {
		border: 1px solid var(--text);
		background: var(--card);
		border-radius: 3px;
		font-size: 13px;
		font-weight: 700;
		padding: 2px 8px;
		cursor: pointer;
	}
	.pad {
		padding: 4px 12px;
	}
	h2 {
		font-size: 18px;
		margin: 20px 0 10px;
	}
	.main h2:first-child {
		margin-top: 0;
	}
	.log-head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
	}
	td a {
		color: var(--text);
	}
	.source {
		font-size: 12px;
	}
	@media (max-width: 900px) {
		.summary {
			grid-template-columns: minmax(0, 1fr);
		}
		h1 {
			font-size: 28px;
		}
		.facts {
			font-size: 14px;
		}
		.headshot {
			width: 96px;
			height: 96px;
		}
	}
</style>

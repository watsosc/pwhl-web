<script lang="ts">
	import { goto } from '$app/navigation';
	import Message from '#lib/components/Message.svelte';
	import Segmented from '#lib/components/Segmented.svelte';
	import TeamLogo from '#lib/components/TeamLogo.svelte';
	import { pct3, signed } from '#lib/format.ts';
	import type { StandingTeam } from '#lib/types.ts';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	let view = $state('standard');
	const seasonId = $derived(data.standings.season_id);
	// Loaded seasons, plus the selected one even if it hasn't been loaded (so the picker
	// never shows blank).
	const seasons = $derived(
		(data.meta?.seasons ?? []).filter(
			(s) => (s.kind !== 'preseason' && s.loaded) || s.id === seasonId
		)
	);
	const selectedLoaded = $derived(
		data.meta?.seasons.find((s) => s.id === seasonId)?.loaded ?? true
	);
	const groups = $derived(data.standings.groups);
	const spots = $derived(data.standings.playoff_spots_per_group);

	type Col = {
		key: string;
		label: string;
		title: string;
		value: (t: StandingTeam) => string | number;
		cls?: (t: StandingTeam) => string;
		expanded?: boolean;
	};
	const cols: Col[] = [
		{ key: 'gp', label: 'GP', title: 'Games played', value: (t) => t.games_played },
		{
			key: 'pts',
			label: 'PTS',
			title: 'Points (3 regulation win, 2 OT/SO win, 1 OT/SO loss)',
			value: (t) => t.points
		},
		{ key: 'rw', label: 'RW', title: 'Regulation wins', value: (t) => t.regulation_wins },
		{ key: 'otw', label: 'OTW', title: 'Overtime wins', value: (t) => t.ot_wins ?? '-' },
		{ key: 'sow', label: 'SOW', title: 'Shootout wins', value: (t) => t.shootout_wins ?? '-' },
		{ key: 'otl', label: 'OTL', title: 'Overtime losses', value: (t) => t.ot_losses ?? '-' },
		{ key: 'sol', label: 'SOL', title: 'Shootout losses', value: (t) => t.shootout_losses ?? '-' },
		{ key: 'rl', label: 'RL', title: 'Regulation losses', value: (t) => t.regulation_losses },
		{
			key: 'pct',
			label: 'PTS%',
			title: 'Points percentage',
			value: (t) => pct3(t.points_pct),
			expanded: true
		},
		{ key: 'gf', label: 'GF', title: 'Goals for', value: (t) => t.goals_for },
		{ key: 'ga', label: 'GA', title: 'Goals against', value: (t) => t.goals_against },
		{
			key: 'diff',
			label: 'DIFF',
			title: 'Goal differential',
			value: (t) => signed(t.goal_differential),
			cls: (t) => (t.goal_differential > 0 ? 'pos' : t.goal_differential < 0 ? 'neg' : '')
		},
		{
			key: 'pp',
			label: 'PP%',
			title: 'Power play percentage',
			value: (t) => t.power_play_pct?.toFixed(1) ?? '-',
			expanded: true
		},
		{
			key: 'pk',
			label: 'PK%',
			title: 'Penalty kill percentage',
			value: (t) => t.penalty_kill_pct?.toFixed(1) ?? '-',
			expanded: true
		},
		{
			key: 'gr',
			label: 'GR',
			title: 'Games remaining',
			value: (t) => t.games_remaining ?? '-',
			expanded: true
		},
		{ key: 'strk', label: 'STRK', title: 'Streak', value: (t) => t.streak ?? '-' }
	];
	const visible = $derived(cols.filter((c) => !c.expanded || view === 'expanded'));
</script>

<svelte:head><title>Standings · PWHL Tracker</title></svelte:head>

<div class="wrap">
	<h1 class="title">Standings</h1>

	<div class="controls">
		<select
			class="select"
			aria-label="Season"
			value={String(seasonId)}
			onchange={(e) => void goto(`/standings?season=${e.currentTarget.value}`)}
		>
			{#each seasons as s (s.id)}<option value={String(s.id)}>{s.name}</option>{/each}
		</select>
		<Segmented
			label="Columns"
			bind:value={view}
			options={[
				{ value: 'standard', label: 'Standard' },
				{ value: 'expanded', label: 'Expanded' }
			]}
		/>
	</div>

	{#if groups.length}
		<p class="note">
			Teams above the line hold a playoff spot: the top {spots}
			{groups.length > 1 ? 'in each conference' : 'in the league'} qualify.
		</p>
		{#each groups as group (group.name)}
			<section class="card group">
				<div class="table-scroll">
					<table class="data">
						<thead>
							<tr>
								<th class="left group-name" colspan="2">{group.name}</th>
								{#each visible as c (c.key)}<th title={c.title}>{c.label}</th>{/each}
							</tr>
						</thead>
						<tbody>
							{#each group.teams as t (t.team.id)}
								<tr
									class={{
										line: t.rank === group.playoff_line_after_rank,
										out: !t.in_playoff_position
									}}
								>
									<td class="rank">{t.rank}</td>
									<td class="left team">
										<a href="/schedule?team={t.team.id}&status=all">
											<TeamLogo team={t.team} size={24} />
											<span class="name">{t.team.name}</span>
											{#if t.clinch}<span
													class="clinch"
													title={t.clinch === 'x' ? 'Clinched playoff spot' : 'Eliminated'}
												>
													{t.clinch}
												</span>{/if}
										</a>
									</td>
									{#each visible as c (c.key)}<td class={[c.cls?.(t), { strong: c.key === 'pts' }]}>
											{c.value(t)}
										</td>{/each}
								</tr>
							{/each}
						</tbody>
					</table>
				</div>
			</section>
		{/each}
		<p class="legend muted">
			<b>x</b> clinched playoff spot · <b>e</b> eliminated · PTS: 3 for a regulation win, 2 for an OT/shootout
			win, 1 for an OT/shootout loss
		</p>
	{:else}
		<Message>
			{selectedLoaded
				? 'No standings for this season yet.'
				: "This season's data hasn't been loaded yet."}
		</Message>
	{/if}
</div>

<style>
	.title {
		font-size: 40px;
		padding: 28px 0 16px;
	}
	.controls {
		display: flex;
		justify-content: space-between;
		gap: 12px;
		flex-wrap: wrap;
		margin-bottom: 16px;
	}
	.note {
		border: 1px solid #cccccc;
		border-radius: var(--radius);
		padding: 10px 14px;
		font-size: 13px;
		background: var(--card);
		margin: 0 0 16px;
	}
	.group {
		margin-bottom: 20px;
		padding: 4px 8px;
	}
	.group-name {
		font-size: 12px !important;
		color: var(--text) !important;
	}
	.rank {
		width: 28px;
		color: var(--text-2);
		text-align: left !important;
	}
	.team a {
		display: inline-flex;
		align-items: center;
		gap: 10px;
		color: var(--text);
		font-weight: 600;
	}
	.clinch {
		font-size: 12px;
		font-weight: 700;
		color: var(--text-2);
	}
	tr.line td {
		border-bottom: 2px solid var(--blue) !important;
	}
	tr.out .name {
		font-weight: 500;
	}
	td.strong {
		font-weight: 800;
	}
	.legend {
		font-size: 13px;
	}
	@media (max-width: 720px) {
		.title {
			font-size: 28px;
		}
		.name {
			display: none;
		}
	}
</style>

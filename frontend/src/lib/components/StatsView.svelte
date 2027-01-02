<script
	lang="ts"
	generics="Row extends { player_id: number; name: string; team_id: number | null; team_code: string | null; rookie: number; position?: string | null }"
>
	import { goto } from '$app/navigation';
	import Message from './Message.svelte';
	import Segmented from './Segmented.svelte';
	import Tabs from './Tabs.svelte';
	import {
		DEFAULT_SORT,
		defaultOrder,
		filtersToSearch,
		PAGE_SIZE,
		SPLITS,
		type Column,
		type Kind,
		type StatFilters
	} from '#lib/stats.ts';
	import type { Meta, StatsPage } from '#lib/types.ts';

	let {
		kind,
		filters,
		result,
		columns,
		meta
	}: {
		kind: Kind;
		filters: StatFilters;
		result: StatsPage<Row>;
		columns: Column<Row>[];
		meta: Meta | null;
	} = $props();

	const base = $derived(`/stats/${kind}`);
	// Loaded seasons, plus the selected one even if it hasn't been loaded.
	const seasons = $derived(
		(meta?.seasons ?? []).filter(
			(s) => (s.kind !== 'preseason' && s.loaded) || s.id === result.season_id
		)
	);
	const selectedLoaded = $derived(
		meta?.seasons.find((s) => s.id === result.season_id)?.loaded ?? true
	);
	const teams = $derived(meta?.teams ?? []);
	const sort = $derived(filters.sort || DEFAULT_SORT[kind]);
	const order = $derived(filters.order || defaultOrder(sort));
	const page = $derived(Math.max(1, Number(filters.page) || 1));
	const pages = $derived(Math.max(1, Math.ceil(result.total / PAGE_SIZE)));
	const visible = $derived(columns.filter((c) => !c.expanded || filters.view === 'expanded'));
	const teamCode = (id: number | null) => teams.find((t) => t.id === id)?.code;

	// Switching Skaters/Goalies keeps the season/team/pool filters.
	const shared = $derived({ ...filters, position: '', sort: '', order: '', page: '' });
	const tabs = $derived([
		{ key: 'skaters', label: 'Skaters', href: `/stats/skaters${filtersToSearch(shared)}` },
		{ key: 'goalies', label: 'Goalies', href: `/stats/goalies${filtersToSearch(shared)}` }
	]);

	function set(patch: Partial<StatFilters>) {
		const next = { ...filters, page: '', ...patch };
		void goto(`${base}${filtersToSearch(next)}`);
	}

	function sortBy(col: Column<Row>) {
		if (!col.sort) return;
		if (col.sort === sort) set({ sort: col.sort, order: order === 'asc' ? 'desc' : 'asc' });
		else set({ sort: col.sort, order: '' });
	}

	let view = $derived(filters.view || 'standard');
</script>

<div class="wrap">
	<h1 class="title">Stats</h1>
	<Tabs items={tabs} active={kind} size="lg" />

	<div class="filters">
		<select
			class="select"
			aria-label="Season"
			value={filters.season || String(result.season_id)}
			onchange={(e) => set({ season: e.currentTarget.value })}
		>
			{#each seasons as s (s.id)}<option value={String(s.id)}>{s.name}</option>{/each}
		</select>
		<select
			class="select"
			aria-label="Team"
			value={filters.team}
			onchange={(e) => set({ team: e.currentTarget.value })}
		>
			<option value="">All teams</option>
			{#each teams as t (t.id)}<option value={String(t.id)}>{t.name}</option>{/each}
		</select>
		{#if kind === 'skaters'}
			<select
				class="select"
				aria-label="Position"
				value={filters.position}
				onchange={(e) => set({ position: e.currentTarget.value })}
			>
				<option value="">All positions</option>
				<option value="F">Forwards</option>
				<option value="C">Centers</option>
				<option value="LW">Left wings</option>
				<option value="RW">Right wings</option>
				<option value="D">Defenders</option>
			</select>
		{/if}
		<select
			class="select"
			aria-label="Player pool"
			value={filters.rookies === '1' ? 'rookies' : filters.active === '1' ? 'active' : ''}
			onchange={(e) =>
				set({
					rookies: e.currentTarget.value === 'rookies' ? '1' : '',
					active: e.currentTarget.value === 'active' ? '1' : ''
				})}
		>
			<option value="">All players</option>
			<option value="rookies">Rookies</option>
			<option value="active">Active players</option>
		</select>
		<select
			class="select"
			aria-label="Minimum games"
			value={filters.min_games}
			onchange={(e) => set({ min_games: e.currentTarget.value })}
		>
			<option value="">Min. GP: any</option>
			{#each [3, 5, 10, 15, 20] as n (n)}<option value={String(n)}>Min. GP: {n}</option>{/each}
		</select>
		<select
			class="select"
			aria-label="Split"
			value={filters.split}
			onchange={(e) =>
				set({ split: e.currentTarget.value, opponent: '', date_from: '', date_to: '' })}
		>
			{#each SPLITS as s (s.value)}<option value={s.value}>
					{s.value ? s.label : 'Select a split'}
				</option>{/each}
		</select>
		{#if filters.split === 'opponent'}
			<select
				class="select"
				aria-label="Opponent"
				value={filters.opponent}
				onchange={(e) => set({ opponent: e.currentTarget.value })}
			>
				<option value="">Choose opponent</option>
				{#each teams as t (t.id)}<option value={String(t.id)}>vs {t.name}</option>{/each}
			</select>
		{:else if filters.split === 'dates'}
			<label class="date">
				From <input
					type="date"
					value={filters.date_from}
					onchange={(e) => set({ date_from: e.currentTarget.value })}
				/>
			</label>
			<label class="date">
				To <input
					type="date"
					value={filters.date_to}
					onchange={(e) => set({ date_to: e.currentTarget.value })}
				/>
			</label>
		{/if}
		<div class="right">
			<Segmented
				label="Columns"
				bind:value={() => view, (v) => set({ view: v === 'expanded' ? 'expanded' : '' })}
				options={[
					{ value: 'standard', label: 'Standard' },
					{ value: 'expanded', label: 'Expanded' }
				]}
			/>
			<a class="reset" href={base}>Reset filters</a>
		</div>
	</div>

	{#if result.split}
		<p class="split-note muted">{result.split.note}</p>
	{/if}

	{#if result.rows.length}
		<div class="card table-card">
			<div class="table-scroll">
				<table class="data">
					<thead>
						<tr>
							<th class="left rank"></th>
							<th class="left">Player</th>
							<th class="left">Team</th>
							{#each visible as c (c.key)}
								<th
									class={{ sorted: c.sort === sort }}
									title={c.title}
									aria-sort={c.sort === sort
										? order === 'asc'
											? 'ascending'
											: 'descending'
										: undefined}
								>
									{#if c.sort}
										<button type="button" class="sort" onclick={() => sortBy(c)}>
											{c.label}{#if c.sort === sort}<span aria-hidden="true">
													{order === 'asc' ? ' ▲' : ' ▼'}
												</span>{/if}
										</button>
									{:else}{c.label}{/if}
								</th>
							{/each}
						</tr>
					</thead>
					<tbody>
						{#each result.rows as row, i (row.player_id)}
							<tr>
								<td class="left rank">{result.offset + i + 1}</td>
								<td class="left player">
									<a href="/players/{row.player_id}">{row.name}</a>
									{#if row.position}<span class="pos">{row.position}</span>{/if}
									{#if row.rookie}<span class="rookie" title="Rookie">R</span>{/if}
								</td>
								<td class="left team">{row.team_code ?? teamCode(row.team_id) ?? ''}</td>
								{#each visible as c (c.key)}<td class={{ sorted: c.sort === sort }}>
										{c.value(row)}
									</td>{/each}
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
		</div>
		<nav class="pager" aria-label="Pages">
			<span class="muted">
				{result.offset + 1}–{result.offset + result.rows.length} of {result.total}
			</span>
			<button class="btn" disabled={page <= 1} onclick={() => set({ page: String(page - 1) })}>
				Previous
			</button>
			<button class="btn" disabled={page >= pages} onclick={() => set({ page: String(page + 1) })}>
				Next
			</button>
		</nav>
	{:else}
		<Message>
			{selectedLoaded
				? 'No players match these filters.'
				: "This season's data hasn't been loaded yet."}
		</Message>
	{/if}
</div>

<style>
	.title {
		font-size: 40px;
		padding: 28px 0 12px;
		color: var(--blue);
	}
	.filters {
		display: flex;
		flex-wrap: wrap;
		gap: 10px;
		align-items: center;
		padding: 16px 0;
	}
	.right {
		margin-left: auto;
		display: flex;
		align-items: center;
		gap: 16px;
	}
	.reset {
		font-weight: 700;
		font-size: 14px;
	}
	.date {
		display: inline-flex;
		gap: 6px;
		align-items: center;
		font-size: 13px;
		font-weight: 600;
	}
	.date input {
		border: 1px solid #ccc;
		border-radius: var(--radius);
		padding: 7px 8px;
	}
	.split-note {
		font-size: 13px;
		margin: 0 0 10px;
	}
	.table-card {
		padding: 0 8px;
	}
	.rank {
		color: var(--text-2);
		width: 32px;
		font-size: 12px;
	}
	.player a {
		color: var(--text);
		font-weight: 600;
	}
	.pos {
		color: var(--text-2);
		font-size: 12px;
		margin-left: 8px;
	}
	.rookie {
		font-size: 10px;
		font-weight: 800;
		color: var(--blue);
		margin-left: 6px;
	}
	.team {
		color: var(--text-2);
	}
	.sort {
		border: none;
		background: none;
		padding: 0;
		font: inherit;
		color: inherit;
		text-transform: inherit;
		cursor: pointer;
	}
	th.sorted {
		color: var(--text);
	}
	.pager {
		display: flex;
		justify-content: flex-end;
		align-items: center;
		gap: 10px;
		padding: 14px 0;
		font-size: 13px;
	}
	.pager .btn:disabled {
		opacity: 0.4;
		cursor: default;
	}
	@media (max-width: 720px) {
		.title {
			font-size: 28px;
		}
		.right {
			margin-left: 0;
		}
	}
</style>

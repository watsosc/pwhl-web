<script lang="ts">
	// Regulation rink (200 x 85 ft) with play-by-play events plotted from the feed's
	// ~600 x 300 grid. The feed keeps orientation fixed: home attacks toward x=0 (left),
	// away toward x=600 (right), every period.
	import { describe, EVENT_LABELS } from '#lib/plays.ts';
	import { clock, periodLabel } from '#lib/format.ts';
	import type { PlayEvent, Team } from '#lib/types.ts';

	let {
		events,
		home,
		away,
		highlightKey = null
	}: { events: PlayEvent[]; home: Team; away: Team; highlightKey?: string | null } = $props();

	const W = 200;
	const H = 85;
	const sx = (x: number) => (x / 600) * W;
	const sy = (y: number) => (y / 300) * H;

	const teamClass = (teamId: number | null) =>
		teamId === home.id ? 'home' : teamId === away.id ? 'away' : 'none';

	const located = $derived(events.filter((e) => e.x !== null && e.y !== null));
	const tooltip = (e: PlayEvent) =>
		`${periodLabel(e.period)} ${clock(e.period_seconds)} · ${EVENT_LABELS[e.type] ?? e.type}: ${describe(e)}`;

	// Faceoff circles and dots (feet).
	const circles = [
		[31, 20.5],
		[31, 64.5],
		[169, 20.5],
		[169, 64.5]
	];
	const neutralDots = [
		[80, 20.5],
		[80, 64.5],
		[120, 20.5],
		[120, 64.5]
	];
</script>

<figure class="rink">
	<svg viewBox="-1 -1 {W + 2} {H + 2}" role="img" aria-label="Rink with event locations">
		<defs>
			<clipPath id="rink-clip"><rect x="0" y="0" width={W} height={H} rx="28" /></clipPath>
		</defs>
		<rect class="ice" x="0" y="0" width={W} height={H} rx="28" />
		<g clip-path="url(#rink-clip)">
			<line class="red" x1="11" y1="0" x2="11" y2={H} />
			<line class="red" x1="189" y1="0" x2="189" y2={H} />
			<line class="blue" x1="75" y1="0" x2="75" y2={H} />
			<line class="blue" x1="125" y1="0" x2="125" y2={H} />
			<line class="center" x1="100" y1="0" x2="100" y2={H} />
			<path class="crease" d="M11 36.5 A6 6 0 0 1 11 48.5 Z" />
			<path class="crease" d="M189 36.5 A6 6 0 0 0 189 48.5 Z" />
			<rect class="net" x="7.7" y="39.5" width="3.3" height="6" />
			<rect class="net" x="189" y="39.5" width="3.3" height="6" />
			<circle class="center-circle" cx="100" cy="42.5" r="15" />
			{#each circles as [cx, cy] (`${cx}-${cy}`)}
				<circle class="fo-circle" {cx} {cy} r="15" />
				<circle class="dot" {cx} {cy} r="1" />
			{/each}
			{#each neutralDots as [cx, cy] (`${cx}-${cy}`)}
				<circle class="dot" {cx} {cy} r="1" />
			{/each}
			<circle class="dot blue-dot" cx="100" cy="42.5" r="0.6" />
		</g>
		<rect class="boards" x="0" y="0" width={W} height={H} rx="28" />

		{#each located as e (e.key)}
			{const x = $derived(sx(e.x!))}
			{const y = $derived(sy(e.y!))}
			{const cls = $derived(teamClass(e.team_id))}
			<g class={['ev', e.type, cls, { hl: e.key === highlightKey }]}>
				<title>{tooltip(e)}</title>
				{#if e.type === 'goal'}
					<circle class="mark" cx={x} cy={y} r="2.6" />
					<circle class="ring" cx={x} cy={y} r="3.8" />
				{:else if e.type === 'blocked_shot'}
					<path
						class="mark"
						d="M{x - 1.3} {y - 1.3} L{x + 1.3} {y + 1.3} M{x + 1.3} {y - 1.3} L{x - 1.3} {y + 1.3}"
					/>
				{:else if e.type === 'hit'}
					<rect
						class="mark"
						x={x - 1.1}
						y={y - 1.1}
						width="2.2"
						height="2.2"
						transform="rotate(45 {x} {y})"
					/>
				{:else if e.type === 'faceoff'}
					<circle class="mark" cx={x} cy={y} r="1" />
				{:else}
					<circle class="mark" cx={x} cy={y} r="1.6" />
				{/if}
				{#if e.key === highlightKey}
					<circle class="pulse" cx={x} cy={y} r="3" />
				{/if}
			</g>
		{/each}
	</svg>
	<figcaption>
		<span><b class="swatch home"></b>◀ {home.code} attacking</span>
		<span>{away.code} attacking ▶<b class="swatch away"></b></span>
	</figcaption>
</figure>

<style>
	.rink {
		margin: 0;
	}
	svg {
		width: 100%;
		height: auto;
		display: block;
	}
	.ice {
		fill: #fdfeff;
	}
	.boards {
		fill: none;
		stroke: #8a8f98;
		stroke-width: 0.8;
	}
	.red {
		stroke: #e9a3ad;
		stroke-width: 0.35;
	}
	.center {
		stroke: #e9a3ad;
		stroke-width: 1;
	}
	.blue {
		stroke: #a9bde6;
		stroke-width: 1;
	}
	.crease {
		fill: #dbe7fb;
		stroke: #e9a3ad;
		stroke-width: 0.3;
	}
	.net {
		fill: none;
		stroke: #c6c9cf;
		stroke-width: 0.3;
	}
	.center-circle,
	.fo-circle {
		fill: none;
		stroke-width: 0.35;
	}
	.center-circle {
		stroke: #a9bde6;
	}
	.fo-circle {
		stroke: #e9a3ad;
	}
	.dot {
		fill: #e9a3ad;
	}
	.blue-dot {
		fill: #a9bde6;
	}

	/* Events: home = blue, away = red. */
	.ev {
		--c: #666;
	}
	.ev.home {
		--c: var(--blue);
	}
	.ev.away {
		--c: var(--red);
	}
	.ev .mark {
		fill: #fff;
		stroke: var(--c);
		stroke-width: 0.5;
	}
	.ev.goal .mark {
		fill: var(--c);
		stroke: #fff;
	}
	.ev.goal .ring {
		fill: none;
		stroke: var(--c);
		stroke-width: 0.4;
	}
	.ev.blocked_shot .mark {
		fill: none;
		stroke-width: 0.6;
	}
	.ev.hit .mark {
		fill: var(--c);
		opacity: 0.55;
		stroke: none;
	}
	.ev.faceoff .mark {
		fill: var(--c);
		stroke: none;
		opacity: 0.4;
	}
	.ev.hl .mark {
		fill: var(--c);
		stroke: #fff;
	}
	.pulse {
		fill: none;
		stroke: var(--c);
		stroke-width: 0.6;
		animation: ping 1.6s ease-out infinite;
		transform-box: fill-box;
		transform-origin: center;
	}
	@keyframes ping {
		from {
			transform: scale(0.6);
			opacity: 1;
		}
		to {
			transform: scale(2.2);
			opacity: 0;
		}
	}
	figcaption {
		display: flex;
		justify-content: space-between;
		font-size: 12px;
		font-weight: 700;
		color: var(--text-2);
		padding: 6px 8px 0;
	}
	.swatch {
		display: inline-block;
		width: 10px;
		height: 10px;
		border-radius: 50%;
		margin: 0 6px;
		vertical-align: -1px;
	}
	.swatch.home {
		background: var(--blue);
	}
	.swatch.away {
		background: var(--red);
	}
</style>

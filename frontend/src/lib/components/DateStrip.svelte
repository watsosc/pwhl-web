<script lang="ts">
	// mlb.com-style 7-day strip with week arrows and a calendar picker.
	import { goto } from '$app/navigation';
	import { addDays, monthDay, todayIso, weekdayShort } from '#lib/format.ts';

	let {
		selected,
		gameDays = new Set<string>(),
		basePath = '/scores'
	}: { selected: string; gameDays?: Set<string>; basePath?: string } = $props();

	const days = $derived(Array.from({ length: 7 }, (_, i) => addDays(selected, i - 3)));
	const today = todayIso();
	let picker: HTMLInputElement | undefined = $state();

	const hrefFor = (day: string) => `${basePath}?date=${day}`;

	function openPicker() {
		if (!picker) return;
		if (typeof picker.showPicker === 'function') picker.showPicker();
		else picker.click();
	}
</script>

<div class="strip">
	<a class="arrow" href={hrefFor(addDays(selected, -7))} aria-label="Previous week">‹</a>
	<ol>
		{#each days as day (day)}
			<li>
				<a
					href={hrefFor(day)}
					class={{ selected: day === selected, nogames: gameDays.size > 0 && !gameDays.has(day) }}
					aria-current={day === selected ? 'date' : undefined}
				>
					<span class="dow">{day === today ? 'TODAY' : weekdayShort(day)}</span>
					<span class="md">{monthDay(day)}</span>
				</a>
			</li>
		{/each}
	</ol>
	<a class="arrow" href={hrefFor(addDays(selected, 7))} aria-label="Next week">›</a>
	<button class="cal" type="button" onclick={openPicker} aria-label="Pick a date">
		<svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
			<path
				fill="currentColor"
				d="M7 2h2v2h6V2h2v2h3a1 1 0 0 1 1 1v15a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1h3V2Zm12 8H5v9h14v-9Z"
			/>
		</svg>
	</button>
	<input
		bind:this={picker}
		class="visually-hidden"
		type="date"
		value={selected}
		onchange={(e) => e.currentTarget.value && void goto(hrefFor(e.currentTarget.value))}
		tabindex="-1"
		aria-hidden="true"
	/>
</div>

<style>
	.strip {
		display: flex;
		align-items: center;
		gap: 4px;
		position: relative;
	}
	ol {
		display: flex;
		margin: 0;
		padding: 0;
		list-style: none;
		overflow-x: auto;
		scrollbar-width: none;
	}
	li a {
		display: flex;
		flex-direction: column;
		align-items: center;
		padding: 6px 8px;
		color: var(--text-2);
		text-decoration: none;
		min-width: 64px;
		border-bottom: 3px solid transparent;
	}
	li a:hover {
		color: var(--text);
	}
	li a.selected {
		color: var(--text);
		border-bottom-color: var(--navy);
	}
	li a.nogames {
		color: var(--text-3);
	}
	.dow {
		font-size: 11px;
		font-weight: 700;
	}
	.md {
		font-size: 16px;
		font-weight: 700;
		white-space: nowrap;
	}
	li a.selected .md,
	li a.selected .dow {
		font-weight: 800;
	}
	.arrow {
		font-size: 30px;
		line-height: 1;
		color: var(--text);
		padding: 0 8px 4px;
		text-decoration: none;
	}
	@media (max-width: 480px) {
		/* Five days fit a phone; keep the selected day in the middle. */
		li:first-child,
		li:last-child {
			display: none;
		}
		li a {
			min-width: 56px;
			padding: 6px 4px;
		}
		.md {
			font-size: 14px;
		}
	}
	.cal {
		border: none;
		background: none;
		color: var(--blue);
		cursor: pointer;
		padding: 6px;
	}
</style>

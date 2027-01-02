<script lang="ts">
	import { page } from '$app/state';
	import favicon from '#lib/assets/favicon.svg';

	// Only the tabs agreed for this site. See README for the mlb.com tabs left out.
	const tabs = [
		{ href: '/news', label: 'News' },
		{ href: '/scores', label: 'Scores', also: ['/games'] },
		{ href: '/schedule', label: 'Schedule' },
		{ href: '/stats', label: 'Stats', also: ['/players'] },
		{ href: '/standings', label: 'Standings' }
	];

	function active(tab: (typeof tabs)[number]): boolean {
		const path = page.url.pathname;
		return [tab.href, ...(tab.also ?? [])].some((p) => path === p || path.startsWith(`${p}/`));
	}
</script>

<header class="site-header">
	<div class="bar wrap">
		<a class="brand" href="/scores" aria-label="PWHL Tracker home">
			<img src={favicon} alt="" width="30" height="30" />
			<span class="wordmark">PWHL <span>Tracker</span></span>
		</a>
		<nav aria-label="Main">
			<ul>
				{#each tabs as tab (tab.href)}
					<li>
						<a
							href={tab.href}
							class={{ active: active(tab) }}
							aria-current={active(tab) ? 'page' : undefined}
						>
							{tab.label}
						</a>
					</li>
				{/each}
			</ul>
		</nav>
	</div>
</header>

<style>
	.site-header {
		background: var(--navy);
		color: #fff;
		position: sticky;
		top: 0;
		z-index: 20;
		box-shadow: 0 2px 4px rgb(0 0 0 / 0.25);
	}
	.bar {
		display: flex;
		align-items: stretch;
		height: 56px;
		gap: 24px;
	}
	.brand {
		display: flex;
		align-items: center;
		gap: 10px;
		color: #fff;
		text-decoration: none;
		flex-shrink: 0;
	}
	.wordmark {
		font-weight: 900;
		font-size: 18px;
		letter-spacing: 0.02em;
		text-transform: uppercase;
	}
	.wordmark span {
		font-weight: 500;
		opacity: 0.85;
	}
	nav {
		overflow-x: auto;
		scrollbar-width: none;
	}
	ul {
		display: flex;
		height: 100%;
		margin: 0;
		padding: 0;
		list-style: none;
	}
	li a {
		display: flex;
		align-items: center;
		height: 100%;
		padding: 0 10px;
		color: #fff;
		font-size: 14px;
		font-weight: 700;
		text-transform: uppercase;
		letter-spacing: 0.02em;
		text-decoration: none;
		border-bottom: 4px solid transparent;
		border-top: 4px solid transparent;
		white-space: nowrap;
	}
	li a:hover {
		border-bottom-color: rgb(255 255 255 / 0.35);
	}
	li a.active {
		border-bottom-color: var(--accent);
	}
	@media (max-width: 720px) {
		.bar {
			gap: 8px;
		}
		.wordmark span {
			display: none;
		}
		li a {
			padding: 0 8px;
			font-size: 13px;
		}
	}
	@media (max-width: 480px) {
		.wordmark {
			display: none;
		}
		li a {
			padding: 0 6px;
			font-size: 12px;
			letter-spacing: 0;
		}
	}
</style>

<script lang="ts">
	// Underlined sub-navigation ("Skaters | Goalies", "Summary | Stats | Awards").
	let {
		items,
		active,
		size = 'md'
	}: {
		items: { href: string; label: string; key: string }[];
		active: string;
		size?: 'md' | 'lg';
	} = $props();
</script>

<nav class="tabs {size}">
	{#each items as item (item.key)}
		<a
			href={item.href}
			class={{ active: item.key === active }}
			aria-current={item.key === active ? 'page' : undefined}
		>
			{item.label}
		</a>
	{/each}
</nav>

<style>
	.tabs {
		display: flex;
		gap: 28px;
		border-bottom: 1px solid var(--line);
		overflow-x: auto;
		scrollbar-width: none;
	}
	a {
		color: var(--text-2);
		font-weight: 700;
		font-size: 16px;
		padding: 10px 0;
		border-bottom: 3px solid transparent;
		margin-bottom: -1px;
		white-space: nowrap;
		text-decoration: none;
	}
	.lg a {
		font-size: 20px;
	}
	a:hover {
		color: var(--text);
	}
	a.active {
		color: var(--text);
		border-bottom-color: var(--navy);
	}
</style>

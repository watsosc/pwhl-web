<script lang="ts">
	import type { Snippet } from 'svelte';

	// Empty / error / info states.
	let { kind = 'empty', children }: { kind?: 'empty' | 'error' | 'info'; children: Snippet } =
		$props();
</script>

<div class="message {kind}" role={kind === 'error' ? 'alert' : undefined}>
	{@render children()}
</div>

<style>
	.message {
		background: var(--card);
		border: 1px solid var(--line);
		border-radius: var(--radius);
		padding: 28px 20px;
		text-align: center;
		color: var(--text-2);
	}
	.error {
		border-color: #f0c2c2;
		color: var(--neg);
	}
	.info {
		text-align: left;
		padding: 12px 14px;
		font-size: 13px;
	}
</style>

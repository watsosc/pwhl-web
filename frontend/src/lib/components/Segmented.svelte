<script lang="ts">
	// "Standard | Expanded" style toggle.
	let {
		options,
		value = $bindable(),
		label
	}: { options: { value: string; label: string }[]; value: string; label: string } = $props();
</script>

<div class="segmented" role="group" aria-label={label}>
	{#each options as option (option.value)}
		<button
			type="button"
			class={{ active: value === option.value }}
			aria-pressed={value === option.value}
			onclick={() => (value = option.value)}
		>
			{option.label}
		</button>
	{/each}
</div>

<style>
	.segmented {
		display: inline-flex;
		border: 1px solid #cccccc;
		border-radius: var(--radius);
		overflow: hidden;
	}
	button {
		border: none;
		background: var(--card);
		padding: 9px 16px;
		font-size: 13px;
		font-weight: 600;
		color: var(--text-2);
		cursor: pointer;
	}
	button + button {
		border-left: 1px solid #cccccc;
	}
	button.active {
		background: #f1f1f1;
		color: var(--text);
	}
</style>

<script lang="ts">
	import type { Team } from '#lib/types.ts';

	let {
		team,
		size = 24
	}: { team: Pick<Team, 'logo_url' | 'code' | 'name'> | null; size?: number } = $props();
</script>

{#if team?.logo_url}
	<img class="logo" src={team.logo_url} alt="" width={size} height={size} loading="lazy" />
{:else}
	<span class="logo placeholder" style:width="{size}px" style:height="{size}px">
		{team?.code ?? ''}
	</span>
{/if}

<style>
	.logo {
		object-fit: contain;
		flex-shrink: 0;
	}
	.placeholder {
		display: inline-grid;
		place-items: center;
		border-radius: 50%;
		background: var(--line);
		font-size: 9px;
		font-weight: 700;
	}
</style>

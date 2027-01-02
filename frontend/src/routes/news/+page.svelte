<script lang="ts">
	import Message from '#lib/components/Message.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	const published = (iso: string) =>
		new Date(iso).toLocaleDateString(undefined, {
			month: 'short',
			day: 'numeric',
			year: 'numeric'
		});
</script>

<svelte:head><title>News · PWHL Tracker</title></svelte:head>

<div class="wrap">
	<h1 class="title">News</h1>

	{#if data.news.items.length}
		<div class="grid">
			{#each data.news.items as item (item.id)}
				<a class="card story" href={item.url} target="_blank" rel="noopener noreferrer">
					{#if item.image_url}<img src={item.image_url} alt="" loading="lazy" />{/if}
					<div class="text">
						<h2>{item.title}</h2>
						{#if item.summary}<p>{item.summary}</p>{/if}
						<span class="muted meta">{item.source} · {published(item.published_at)}</span>
					</div>
				</a>
			{/each}
		</div>
	{:else}
		<Message>
			<p><b>News is coming soon.</b></p>
			<p>Stories from around the league will appear here once news sources are connected.</p>
			<p><a href="/scores">See today's scores ›</a></p>
		</Message>
	{/if}
</div>

<style>
	.title {
		font-size: 40px;
		padding: 28px 0 16px;
	}
	.grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
		gap: 16px;
	}
	.story {
		color: var(--text);
		text-decoration: none;
		overflow: hidden;
	}
	.story img {
		width: 100%;
		aspect-ratio: 16 / 9;
		object-fit: cover;
	}
	.text {
		padding: 12px 14px 16px;
	}
	h2 {
		font-size: 17px;
		margin-bottom: 6px;
	}
	.story:hover h2 {
		color: var(--blue);
	}
	p {
		margin: 0 0 8px;
		font-size: 14px;
		color: var(--text-2);
	}
	.meta {
		font-size: 12px;
	}
	@media (max-width: 720px) {
		.title {
			font-size: 28px;
		}
	}
</style>

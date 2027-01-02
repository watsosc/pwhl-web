<script lang="ts">
	import { page } from '$app/state';
	import Message from '#lib/components/Message.svelte';
</script>

<svelte:head><title>{page.status} · PWHL Tracker</title></svelte:head>

<div class="wrap">
	<h1 class="page-title">{page.status === 404 ? 'Not found' : 'Something went wrong'}</h1>
	<Message kind={page.status === 404 ? 'empty' : 'error'}>
		<p>{page.error?.message ?? 'Unexpected error'}</p>
		<p><a href="/scores">Back to scores</a></p>
	</Message>
</div>

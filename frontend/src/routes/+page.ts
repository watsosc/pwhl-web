import { redirect } from '@sveltejs/kit';

// The logo/home goes to today's scores: the most useful page while News is empty.
export function load() {
	redirect(307, '/scores');
}

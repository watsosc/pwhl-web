import { defineConfig } from 'vitest/config';
import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';

// The backend API. In production the site is served from the same origin as the API
// (Caddy proxies /api), so the frontend always calls relative /api/... URLs and the dev
// server proxies them here.
const API_TARGET = process.env.PWHL_API_URL ?? 'http://127.0.0.1:8000';

export default defineConfig({
	plugins: [
		sveltekit({
			compilerOptions: {
				// Force runes mode for the project, except for libraries. Can be removed in svelte 6.
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes('node_modules') ? undefined : true
			},
			// Client-rendered SPA: every route falls back to 200.html and fetches from /api.
			adapter: adapter({ fallback: '200.html', precompress: true })
		})
	],
	server: {
		proxy: {
			'/api': API_TARGET,
			'/healthz': API_TARGET
		}
	},
	test: {
		expect: { requireAssertions: true },
		projects: [
			{
				extends: './vite.config.ts',
				test: {
					name: 'server',
					environment: 'node',
					include: ['src/**/*.{test,spec}.{js,ts}'],
					exclude: ['src/**/*.svelte.{test,spec}.{js,ts}']
				}
			}
		]
	}
});

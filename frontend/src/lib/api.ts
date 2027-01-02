// Thin client for the backend API. All calls are same-origin (`/api/...`): the Vite dev
// server proxies them in development and Caddy does in production.

export class ApiError extends Error {
	constructor(
		readonly status: number,
		message: string
	) {
		super(message);
	}
}

/** The viewer's IANA time zone; the API uses it to decide what a "day" is. */
export function viewerTimeZone(): string {
	try {
		return Intl.DateTimeFormat().resolvedOptions().timeZone || 'America/Toronto';
	} catch {
		return 'America/Toronto';
	}
}

type Params = Record<string, string | number | boolean | null | undefined>;

export function apiUrl(path: string, params: Params = {}): string {
	const search = new URLSearchParams();
	for (const [key, value] of Object.entries(params)) {
		if (value === null || value === undefined || value === '' || value === false) continue;
		search.set(key, String(value));
	}
	const qs = search.toString();
	return qs ? `${path}?${qs}` : path;
}

/**
 * GET a JSON endpoint. Pass SvelteKit's `fetch` from load functions so requests are
 * tracked for invalidation.
 */
export async function api<T>(
	fetchFn: typeof fetch,
	path: string,
	params: Params = {},
	{ withTz = false }: { withTz?: boolean } = {}
): Promise<T> {
	const url = apiUrl(path, withTz ? { ...params, tz: viewerTimeZone() } : params);
	const response = await fetchFn(url, { headers: { accept: 'application/json' } });
	if (!response.ok) {
		let detail = response.statusText;
		try {
			const body = (await response.json()) as { detail?: unknown };
			if (typeof body.detail === 'string') detail = body.detail;
		} catch {
			// not JSON
		}
		throw new ApiError(response.status, detail);
	}
	return response.json() as Promise<T>;
}

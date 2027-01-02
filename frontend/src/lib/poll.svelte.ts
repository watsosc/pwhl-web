import { invalidate } from '$app/navigation';

/**
 * Re-run load functions that `depends(key)` every `ms` while `active()` is true and the tab
 * is visible. Call from a component's script; cleans up automatically.
 */
export function pollWhile(key: string, active: () => boolean, ms = 30_000): void {
	$effect(() => {
		if (!active()) return;
		const refresh = () => {
			if (document.visibilityState === 'visible') void invalidate(key);
		};
		const timer = setInterval(refresh, ms);
		const onVisible = refresh;
		document.addEventListener('visibilitychange', onVisible);
		return () => {
			clearInterval(timer);
			document.removeEventListener('visibilitychange', onVisible);
		};
	});
}

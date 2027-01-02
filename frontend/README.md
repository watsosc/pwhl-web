# PWHL Tracker: frontend

SvelteKit 3 / Svelte 5 single-page app, styled after mlb.com. Every page renders in the
browser from the backend API (`/api/...`). Live pages re-fetch every 30 seconds while a game
is in progress.

## Pages

| Tab       | Route                                                    | Notes                                                                              |
| --------- | -------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| News      | `/news`                                                  | empty state until news sources are added                                           |
| Scores    | `/scores?date=YYYY-MM-DD`                                | mlb.com-style date strip and score cards (live / final / upcoming)                 |
|           | `/games/{id}?tab=gameday\|box\|preview`                  | linescore header; Gameday = rink view + play-by-play; Box Score; Preview           |
| Schedule  | `/schedule?team=&home_away=&status=upcoming\|final\|all` | grouped by the viewer's local date                                                 |
| Stats     | `/stats/skaters`, `/stats/goalies`                       | filters, splits, sortable columns and Standard/Expanded views, all kept in the URL |
| Standings | `/standings?season=`                                     | by conference, clinch markers, playoff line, Standard/Expanded                     |
| (player)  | `/players/{id}?tab=summary\|stats\|awards`               | linked from stats, box scores and plays                                            |

`/` redirects to `/scores`. All dates and times use the viewer's time zone. The browser's
IANA zone is sent to the API as `?tz=`.

## Development

Run the backend first (`cd ../backend && uv run uvicorn pwhl_tracker.api.main:app`, port
8000). Then:

```sh
npm install
npm run dev          # http://localhost:5173, /api proxied to PWHL_API_URL (default :8000)
npm run check        # svelte-check / TypeScript
npm run lint         # prettier + eslint
npm test             # vitest unit tests
npm run build        # static SPA in build/ (200.html fallback, precompressed)
```

To develop against the deployed backend instead, open an SSH tunnel
(`gcloud compute ssh workout-tracker ... -- -L 8081:127.0.0.1:8081`) and run
`PWHL_API_URL=http://127.0.0.1:8081 npm run dev`.

## Conventions

- SvelteKit 3: `#lib/...` imports (with a `.ts` extension for TS modules), `$app/state`,
  config in `vite.config.ts`.
- Svelte 5 runes. Use `class={{ ... }}` instead of `class:`, and `{const x = $derived(...)}`
  instead of `{@const}` (both deprecated).
- Styling: global tokens and table styles in `src/app.css` (mlb.com palette: navy `#041e42`,
  blue `#0048c7`, red `#bc0022`). Component styles are scoped.
- The `svelte/no-navigation-without-resolve` lint rule is disabled because the site is served
  from the domain root (see `eslint.config.js`).

## Deployment

Not wired up yet. The build is a static folder that Caddy on the VM can serve, with
`try_files {path} /200.html` and `/api/*` proxied to `127.0.0.1:8081`, once the site has a
hostname.

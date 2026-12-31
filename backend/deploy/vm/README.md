# Deploying to the shared GCE VM

The backend runs on the `workout-tracker` e2-micro (project `workout-tracker-99426`,
us-central1-a), alongside the workout app. It's a native systemd service; Docker isn't used
because it costs RAM this VM doesn't have spare.

```
GitHub main ──CI (lint, tests, docker build)──► deploy branch
                                                     │ polled every 5 min
VM: pwhl-update.timer ─► /usr/local/sbin/pwhl-update ─► git checkout, uv sync, restart,
                                                         health check, rollback on failure
    pwhl-api.service  ─► uvicorn on 127.0.0.1:8081 (API + sync worker), MemoryMax=256M
    Caddy (optional)  ─► https://$PWHL_HOST ─► 127.0.0.1:8081
```

| What | Where |
|---|---|
| Code (git checkout of `deploy`) | `/opt/pwhl-web` (owned by `pwhl`) |
| Database + uv-managed Python | `/var/lib/pwhl` |
| Settings | `/etc/pwhl/pwhl.env` (see `backend/README.md` for variables) |
| Units | `/etc/systemd/system/pwhl-api.service`, `pwhl-update.{service,timer}` |
| Updater | `/usr/local/sbin/pwhl-update` (copied from `update.sh` by bootstrap) |
| Caddy site | `/etc/caddy/pwhl.caddy`, imported from `/etc/caddy/Caddyfile` |

## First install

The `deploy` branch must exist first. CI creates it on the first green push to `main`.

```sh
gcloud compute ssh workout-tracker --project workout-tracker-99426 --zone us-central1-a
curl -fsSL https://raw.githubusercontent.com/watsosc/pwhl-web/main/backend/deploy/vm/bootstrap.sh -o pwhl-bootstrap.sh
sudo bash pwhl-bootstrap.sh            # ~3 minutes; safe to re-run
```

This adds a 1 GB swap file if there is none (it benefits both apps), creates the `pwhl` user,
installs uv, clones and installs the app, loads the current season, and starts the service
and the update timer.

## Adding a public hostname later

Create the DuckDNS subdomain and point it at the VM's IP. The VM's DuckDNS updater has to
include the new subdomain if the IP is ephemeral. Then:

```sh
sudo PWHL_HOST=<name>.duckdns.org bash pwhl-bootstrap.sh
```

Until then, reach the API through an SSH tunnel:

```sh
gcloud compute ssh workout-tracker --project workout-tracker-99426 --zone us-central1-a -- -L 8081:127.0.0.1:8081
# then open http://localhost:8081/docs
```

The workout app's `bootstrap_gce_vm.sh` rewrites `/etc/caddy/Caddyfile` from a template. If
it's ever re-run, re-run this bootstrap with `PWHL_HOST` to restore the `import` line.

## Operating

```sh
systemctl status pwhl-api                    # service state + memory vs MemoryMax
journalctl -u pwhl-api -f                    # app + sync worker logs
journalctl -u pwhl-update --since today      # deploy history
sudo systemctl start pwhl-update             # deploy now instead of waiting for the timer
curl -s localhost:8081/api/meta | python3 -m json.tool | grep -A3 '"job"'   # sync job status

# Manual rollback: point the deploy branch at a good commit (e.g. from your laptop)
git push --force origin <good-sha>:deploy
```

A commit that fails its health check is rolled back and recorded in
`/var/lib/pwhl/.failed-deploy`. It won't be retried. Pushing a new commit clears it.

Changes to `update.sh` or the unit files are **not** applied automatically, by design: a
pushed commit can't change what runs as root. Re-run the bootstrap to apply them.

## Security notes

- The app runs as the unprivileged `pwhl` user in a systemd sandbox
  (`ProtectSystem=strict`, `ProtectHome`, `NoNewPrivileges`, writable only `/var/lib/pwhl`).
  `/opt` is replaced by an empty tmpfs with only `/opt/pwhl-web` bound in, so the service
  can't see `/opt/workout-app` (whose `workout.db` is world-readable) or `/home`.
- GitHub has no credentials for the VM. The VM pulls from a public repo.
- Recommended for the VM in general: the project's default firewall rules
  `default-allow-ssh` (22) and `default-allow-rdp` (3389) are open to `0.0.0.0/0`. Restrict
  SSH to IAP (`35.235.240.0/20`) and delete the RDP rule. The workout app's
  `deploy_gce.sh` would then need `--tunnel-through-iap`.

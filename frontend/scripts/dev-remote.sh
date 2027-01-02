#!/usr/bin/env bash
# Run the frontend locally against the real backend on the GCE VM.
# Opens an SSH tunnel (VM 127.0.0.1:8081 -> localhost:$LOCAL_PORT), starts the dev server
# pointed at it, and closes the tunnel when you stop the server (Ctrl-C).
set -euo pipefail

VM="${VM:-workout-tracker}"
PROJECT="${PROJECT:-workout-tracker-99426}"
ZONE="${ZONE:-us-central1-a}"
LOCAL_PORT="${LOCAL_PORT:-8081}"

cd "$(dirname "$0")/.."

gcloud compute ssh "$VM" --project "$PROJECT" --zone "$ZONE" --quiet -- \
	-N -o ExitOnForwardFailure=yes -L "${LOCAL_PORT}:127.0.0.1:8081" &
TUNNEL_PID=$!
trap 'kill "$TUNNEL_PID" 2>/dev/null || true' EXIT

echo "[dev-remote] waiting for tunnel on localhost:${LOCAL_PORT}..."
for _ in $(seq 1 30); do
	if curl -fs "http://127.0.0.1:${LOCAL_PORT}/healthz" >/dev/null; then
		echo "[dev-remote] connected to the VM backend"
		break
	fi
	if ! kill -0 "$TUNNEL_PID" 2>/dev/null; then
		echo "[dev-remote] tunnel failed (is port ${LOCAL_PORT} already in use?)" >&2
		exit 1
	fi
	sleep 1
done

PWHL_API_URL="http://127.0.0.1:${LOCAL_PORT}" npx vite dev "$@"

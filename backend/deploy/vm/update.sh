#!/usr/bin/env bash
# Pull-based deploy for the PWHL tracker, run by pwhl-update.timer every 5 minutes.
#
# CI fast-forwards the `deploy` branch only after tests pass on main, so this script just
# follows that branch: fetch -> if changed, check out, uv sync, restart (which migrates),
# health check, and roll back to the previous commit if the new one doesn't come up healthy.
#
# Installed to /usr/local/sbin/pwhl-update by bootstrap.sh. Runs as root; git/uv run as the
# unprivileged app user.
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/pwhl-web}"
APP_USER="${APP_USER:-pwhl}"
BRANCH="${BRANCH:-deploy}"
PORT="${PORT:-8081}"
SERVICE="${SERVICE:-pwhl-api}"
DATA_DIR="${DATA_DIR:-/var/lib/pwhl}"
LOCK_FILE="/run/pwhl-update.lock"
# Remembers a commit that failed its health check so we don't retry (and briefly take the
# site down) every 5 minutes; the next new commit on the branch clears it.
FAILED_FILE="${DATA_DIR}/.failed-deploy"

log() { echo "[pwhl-update] $*"; }

as_app() {
	runuser -u "${APP_USER}" -- env \
		HOME="${DATA_DIR}" \
		UV_CACHE_DIR="${DATA_DIR}/.cache/uv" \
		UV_PYTHON_INSTALL_DIR="${DATA_DIR}/python" \
		PATH="/usr/local/bin:/usr/bin:/bin" \
		"$@"
}

healthy() {
	local i
	for ((i = 1; i <= 45; i++)); do
		if curl -fsS --max-time 3 "http://127.0.0.1:${PORT}/healthz" >/dev/null 2>&1; then
			return 0
		fi
		sleep 1
	done
	return 1
}

install_commit() {
	local commit="$1"
	as_app git -C "${APP_DIR}" checkout --quiet --force --detach "${commit}"
	(cd "${APP_DIR}/backend" && as_app uv sync --frozen --no-dev --quiet)
	# Database migrations run on app startup, so a restart applies them. Migrations are
	# additive, so rolling back the code keeps working against a migrated database.
	systemctl restart "${SERVICE}"
}

main() {
	exec 9>"${LOCK_FILE}"
	if ! flock -n 9; then
		log "another update is running; skipping"
		exit 0
	fi

	as_app git -C "${APP_DIR}" fetch --quiet origin "${BRANCH}"
	local current target
	current="$(as_app git -C "${APP_DIR}" rev-parse HEAD)"
	target="$(as_app git -C "${APP_DIR}" rev-parse "origin/${BRANCH}")"
	if [[ "${current}" == "${target}" ]]; then
		exit 0
	fi
	if [[ -f "${FAILED_FILE}" && "$(cat "${FAILED_FILE}")" == "${target}" ]]; then
		exit 0 # already failed once; wait for a fix to be pushed
	fi

	log "deploying ${target:0:12} (was ${current:0:12})"
	install_commit "${target}"
	if healthy; then
		rm -f "${FAILED_FILE}"
		log "deployed ${target:0:12}"
		return 0
	fi
	echo "${target}" >"${FAILED_FILE}"

	log "ERROR: ${target:0:12} failed its health check; rolling back to ${current:0:12}" \
		"(it won't be retried; push a fix to deploy again)"
	journalctl -u "${SERVICE}" -n 50 --no-pager || true
	install_commit "${current}"
	if healthy; then
		log "rolled back to ${current:0:12}"
	else
		log "ERROR: rollback to ${current:0:12} is also unhealthy"
	fi
	exit 1
}

main "$@"

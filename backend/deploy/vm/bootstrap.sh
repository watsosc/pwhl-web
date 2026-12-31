#!/usr/bin/env bash
# One-time (idempotent) setup of the PWHL tracker on a Debian 12 VM shared with other apps.
#
# Run ON the VM as a sudo-capable user:
#   curl -fsSL https://raw.githubusercontent.com/watsosc/pwhl-web/main/backend/deploy/vm/bootstrap.sh -o bootstrap.sh
#   sudo bash bootstrap.sh
#
# What it does (each step is skipped if already done):
#   1. adds a swap file (default 1G) if the VM has no swap, with low swappiness
#   2. creates the unprivileged `pwhl` system user and /var/lib/pwhl (data) + /opt/pwhl-web (code)
#   3. installs uv (pinned) to /usr/local/bin
#   4. clones the repo (deploy branch) and installs the backend with a uv-managed Python 3.13
#   5. writes /etc/pwhl/pwhl.env (only if missing)
#   6. creates the database and loads the current season (LOAD_SEASON=0 to skip)
#   7. installs + starts pwhl-api.service and pwhl-update.timer, installs /usr/local/sbin/pwhl-update
#   8. if PWHL_HOST is set: adds a Caddy site for it via /etc/caddy/pwhl.caddy (validated, with
#      automatic restore of the previous Caddyfile on failure)
#
# Optional env:
#   REPO_URL=https://github.com/watsosc/pwhl-web.git
#   BRANCH=deploy           # CI keeps this branch at the latest commit that passed tests
#   PWHL_HOST=              # e.g. pwhl-example.duckdns.org; leave empty to skip Caddy
#   SWAP_SIZE=1G            # set to 0 to skip
#   LOAD_SEASON=1
#   UV_VERSION=0.11.21
#   SKIP_SYSTEMD=0          # 1 = don't touch systemd/Caddy (used for container testing)
set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/watsosc/pwhl-web.git}"
BRANCH="${BRANCH:-deploy}"
APP_USER="${APP_USER:-pwhl}"
APP_DIR="${APP_DIR:-/opt/pwhl-web}"
DATA_DIR="${DATA_DIR:-/var/lib/pwhl}"
ENV_FILE="/etc/pwhl/pwhl.env"
PORT="${PORT:-8081}"
PWHL_HOST="${PWHL_HOST:-}"
SWAP_SIZE="${SWAP_SIZE:-1G}"
LOAD_SEASON="${LOAD_SEASON:-1}"
UV_VERSION="${UV_VERSION:-0.11.21}"
SKIP_SYSTEMD="${SKIP_SYSTEMD:-0}"

log() { echo "[pwhl-bootstrap] $*"; }

if [[ "${EUID}" -ne 0 ]]; then
	echo "Run with sudo: sudo bash $0" >&2
	exit 1
fi

as_app() {
	runuser -u "${APP_USER}" -- env \
		HOME="${DATA_DIR}" \
		UV_CACHE_DIR="${DATA_DIR}/.cache/uv" \
		UV_PYTHON_INSTALL_DIR="${DATA_DIR}/python" \
		PATH="/usr/local/bin:/usr/bin:/bin" \
		"$@"
}

ensure_swap() {
	if [[ "${SWAP_SIZE}" == "0" ]]; then
		log "swap: skipped (SWAP_SIZE=0)"
		return
	fi
	if [[ -n "$(/sbin/swapon --show --noheadings 2>/dev/null)" ]]; then
		log "swap: already active"
		return
	fi
	log "swap: creating ${SWAP_SIZE} /swapfile"
	if [[ ! -f /swapfile ]]; then
		fallocate -l "${SWAP_SIZE}" /swapfile
		chmod 600 /swapfile
		/sbin/mkswap /swapfile >/dev/null
	fi
	/sbin/swapon /swapfile
	grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >>/etc/fstab
	# Only swap under real pressure (deploy builds, apt upgrades), not routinely.
	echo 'vm.swappiness=10' >/etc/sysctl.d/99-swap.conf
	sysctl -q -p /etc/sysctl.d/99-swap.conf
}

ensure_packages() {
	local missing=()
	for cmd in git curl; do
		command -v "${cmd}" >/dev/null 2>&1 || missing+=("${cmd}")
	done
	if ((${#missing[@]})); then
		log "installing ${missing[*]}"
		apt-get update -qq
		DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git curl ca-certificates >/dev/null
	fi
}

ensure_user() {
	if ! id "${APP_USER}" >/dev/null 2>&1; then
		log "creating system user ${APP_USER}"
		useradd --system --home-dir "${DATA_DIR}" --shell /usr/sbin/nologin "${APP_USER}"
	fi
	install -d -o "${APP_USER}" -g "${APP_USER}" -m 0750 "${DATA_DIR}"
	install -d -o "${APP_USER}" -g "${APP_USER}" -m 0755 "${APP_DIR}"
}

ensure_uv() {
	if command -v uv >/dev/null 2>&1 && [[ "$(uv --version | awk '{print $2}')" == "${UV_VERSION}" ]]; then
		log "uv ${UV_VERSION}: present"
		return
	fi
	log "installing uv ${UV_VERSION}"
	curl -LsSf "https://astral.sh/uv/${UV_VERSION}/install.sh" |
		env UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh >/dev/null
}

ensure_checkout() {
	if [[ ! -d "${APP_DIR}/.git" ]]; then
		log "cloning ${REPO_URL} (${BRANCH})"
		as_app git clone --quiet --branch "${BRANCH}" "${REPO_URL}" "${APP_DIR}"
	else
		log "checkout exists; updating to origin/${BRANCH}"
		as_app git -C "${APP_DIR}" fetch --quiet origin "${BRANCH}"
		as_app git -C "${APP_DIR}" checkout --quiet --force --detach "origin/${BRANCH}"
	fi
	log "installing backend (uv sync)"
	(cd "${APP_DIR}/backend" && as_app uv sync --frozen --no-dev --quiet)
}

ensure_env_file() {
	install -d -o root -g "${APP_USER}" -m 0750 "$(dirname "${ENV_FILE}")"
	if [[ -f "${ENV_FILE}" ]]; then
		log "${ENV_FILE}: exists, leaving as is"
		return
	fi
	log "writing ${ENV_FILE}"
	cat >"${ENV_FILE}" <<EOF
# PWHL tracker settings (see backend/README.md). Restart pwhl-api after editing.
PWHL_DATABASE_PATH=${DATA_DIR}/pwhl.db
PWHL_RUN_WORKER=true
PWHL_PLAYOFF_SPOTS_PER_GROUP=4
EOF
	chown root:"${APP_USER}" "${ENV_FILE}"
	chmod 0640 "${ENV_FILE}"
}

load_data() {
	local admin="${APP_DIR}/backend/.venv/bin/pwhl-admin"
	as_app env PWHL_DATABASE_PATH="${DATA_DIR}/pwhl.db" "${admin}" init-db
	if [[ "${LOAD_SEASON}" == "1" ]]; then
		local loaded
		loaded="$(as_app "${APP_DIR}/backend/.venv/bin/python" -c "
import sqlite3, sys
row = sqlite3.connect(sys.argv[1]).execute(
    'SELECT loaded_at FROM seasons WHERE is_current = 1').fetchone()
print(row[0] if row and row[0] else '')" "${DATA_DIR}/pwhl.db")"
		if [[ -n "${loaded}" ]]; then
			log "current season already loaded"
		else
			log "loading the current season (takes ~2 minutes)"
			as_app env PWHL_DATABASE_PATH="${DATA_DIR}/pwhl.db" "${admin}" load-season
		fi
	fi
}

install_services() {
	local src="${APP_DIR}/backend/deploy/vm"
	log "installing systemd units and /usr/local/sbin/pwhl-update"
	install -m 0755 "${src}/update.sh" /usr/local/sbin/pwhl-update
	install -m 0644 "${src}/pwhl-api.service" /etc/systemd/system/pwhl-api.service
	install -m 0644 "${src}/pwhl-update.service" /etc/systemd/system/pwhl-update.service
	install -m 0644 "${src}/pwhl-update.timer" /etc/systemd/system/pwhl-update.timer
	systemctl daemon-reload
	systemctl enable --now pwhl-api.service
	systemctl restart pwhl-api.service
	systemctl enable --now pwhl-update.timer

	log "waiting for the API on 127.0.0.1:${PORT}"
	local i
	for ((i = 1; i <= 45; i++)); do
		if curl -fs --max-time 3 "http://127.0.0.1:${PORT}/healthz" 2>/dev/null; then
			echo
			return 0
		fi
		sleep 1
	done
	echo "ERROR: pwhl-api did not become healthy" >&2
	journalctl -u pwhl-api -n 80 --no-pager >&2 || true
	exit 1
}

configure_caddy() {
	if [[ -z "${PWHL_HOST}" ]]; then
		log "caddy: skipped (set PWHL_HOST=<subdomain> and re-run to add the site)"
		return
	fi
	local site=/etc/caddy/pwhl.caddy main=/etc/caddy/Caddyfile backup
	backup="$(mktemp)"
	cp "${main}" "${backup}"
	log "caddy: site ${PWHL_HOST} -> 127.0.0.1:${PORT}"
	cat >"${site}" <<EOF
# Managed by pwhl-web bootstrap.sh
${PWHL_HOST} {
	encode zstd gzip
	reverse_proxy 127.0.0.1:${PORT}
}
EOF
	# A separate file plus one import line, so other apps' Caddyfile templates stay readable.
	# NB: if another bootstrap rewrites the Caddyfile, re-run this script to restore the import.
	grep -qxF "import ${site}" "${main}" || printf '\nimport %s\n' "${site}" >>"${main}"
	if caddy validate --config "${main}" >/dev/null 2>&1; then
		systemctl reload caddy
		log "caddy: reloaded"
	else
		echo "ERROR: Caddy config invalid; restoring previous Caddyfile" >&2
		cp "${backup}" "${main}"
		caddy validate --config "${main}" >&2 || true
		exit 1
	fi
	rm -f "${backup}"
}

main() {
	ensure_swap
	ensure_packages
	ensure_user
	ensure_uv
	ensure_checkout
	ensure_env_file
	load_data
	if [[ "${SKIP_SYSTEMD}" == "1" ]]; then
		log "SKIP_SYSTEMD=1: not installing services or Caddy"
		return
	fi
	install_services
	configure_caddy
	log "done. Memory now:"
	free -m
}

main "$@"

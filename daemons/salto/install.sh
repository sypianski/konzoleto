#!/usr/bin/env bash
# salto — installs the daemon for the current user (no sudo): program, user service, settings from the overlay.
#   bash install.sh [--take-over]
# Refuses, without changing anything, when salto is already installed from another source; --take-over is the explicit way
# to replace that installation (backups are kept, uninstall.sh brings it back). Everything is in wspolne/daemon.sh.
set -euo pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
. "$HERE/../../wspolne/migrate.sh"; migrate_run "$HERE/../.."; HERE=$(cd "$HERE" && pwd -P)   # an installation under the former name
. "$HERE/../../wspolne/daemon.sh"
daemon_install salto "$@"

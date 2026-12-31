#!/usr/bin/env bash
# salto — removes the installation made by install.sh and restores what it replaced (no sudo). An installation that did
# not come from this repo is left alone. Everything is in wspolne/daemon.sh.
set -euo pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
. "$HERE/../../wspolne/daemon.sh"
daemon_uninstall salto

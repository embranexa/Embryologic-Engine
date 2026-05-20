#!/usr/bin/env bash

# SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# source "$SCRIPT_DIR/../common.sh"

launch_decoupled_process() {
    "$@" >/dev/null 2>&1 & disown
}

launch_reaper() {
    log info "REAPER" "Launching"

    launch_decoupled_process /opt/REAPER/reaper
}
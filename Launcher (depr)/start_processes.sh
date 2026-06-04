#!/usr/bin/env bash

# exit the script if any command returns a non-zero exit status
# apply to sink file (main.sh)
# set -e
# isolate to file
set +e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

source "$SCRIPT_DIR/logger.sh"

source "$SCRIPT_DIR/processes/mediapipe.sh"
source "$SCRIPT_DIR/processes/reaper.sh"
source "$SCRIPT_DIR/processes/touchdesigner.sh"

connect_process() {
    case "$1" in
        mediapipe)
            launch_mediapipe
            wait_for_mediapipe
            log success "MediaPipe" "Launched"
            ;;
        reaper)
            launch_reaper
            log success "Reaper" "Launched"
            ;;
        touchdesigner)
            launch_touchdesigner
            log success "TouchDesigner" "Launched"
            ;;
        *)
            echo "usage: connect_process mediapipe|reaper|touchdesigner"
            ;;
    esac
}

PROCESSES=("mediapipe" "reaper" "touchdesigner")
# PROCESSES=("touchdesigner")

connect_processes() {

    local check_devices_flag="$1"

    if [[ $check_devices_flag == true ]] && ! check_devices; then
        log error "Main" "Device(s) Missing; Aborting"
        return 1
    fi

    log info "Main" "All Devices accounted for; Proceeding"

    if check_processes "down"; then
        log info "Main" "All Processes disconnected; Proceeding"
    else
        log error "Main" "Process(es) leftover; terminate first (2). Aborting"
        return 1
    fi

    log info "Main" "Connecting Processes"

    for comp in "${PROCESSES[@]}"; do
        connect_process "$comp"
    done
}

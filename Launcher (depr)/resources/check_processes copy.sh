SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/logger.sh"

source "$SCRIPT_DIR/processes/touchdesigner.sh"

declare -A PROCESS_PATTERNS=(
    [Reaper]="/opt/REAPER/reaper"
    [MediaPipe]="mediapipe"
    [TouchDesigner]="TouchDesigner.exe"
)

get_pids() {
    local process="$1"
    pgrep -f -- "${PROCESS_PATTERNS[$process]}" 2>/dev/null || true
}

check_process() {
    local process="$1"

    if [[ -n "$(get_pids "$process")" ]]; then
        log success "Process Monitor" "$process: CONNECTED"
        return 0
    else
        log error "Process Monitor" "$process: NOT CONNECTED"
        return 1
    fi
}

check_processes() {

    local overall_status=1

    for process in "${!PROCESS_PATTERNS[@]}"; do

        if check_process "$process"; then
            overall_status=0
        else
            # overall_status=1
            :
        fi

    done

    return $overall_status
}

close_process() {

    local process="$1"

    local pids
    pids=$(get_pids "$process")

    if [[ -z "$pids" ]]; then
        log error "Process Manager" "$process: NOT RUNNING"
        return 1
    fi

    # Special handling for TouchDesigner (Wine/Bottles tree)
    if [[ "$process" == "TouchDesigner" ]]; then

        log info "Process Manager" "Closing TouchDesigner (tree kill)"

        pkill -fi "TouchDesigner.exe"
        pkill -fi "start.exe"

        sleep 2

        # force cleanup if needed
        pkill -9 -fi "TouchDesigner.exe" 2>/dev/null
        pkill -9 -fi "start.exe" 2>/dev/null

    else
        # normal processes
        kill $pids
    fi

    log success "Process Manager" "$process: DISCONNECTED"
}

close_processes() {

    local overall_status=0

    for process in "${!PROCESS_PATTERNS[@]}"; do

        if close_process "$process"; then
            :
        else
            overall_status=1
        fi

    done

    return $overall_status
}

close_processes
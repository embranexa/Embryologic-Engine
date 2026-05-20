#!/usr/bin/env bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/logger.sh"

source "$SCRIPT_DIR/check_processes.sh"
source "$SCRIPT_DIR/check_devices.sh"
source "$SCRIPT_DIR/start_processes.sh"

main() {
    clear

    log info "Launcher" "Embra Nexa"
    echo -e "-------------------\n\nChoose an action:\n1) Start\n2) Stop\n3) Status\n4) Devices\nq) Quit"

    while true; do


        read -p "Enter choice: " choice

        case "$choice" in
            1) connect_processes ;;
            2) close_processes ;;
            3) check_processes "up" ;;
            4) check_devices ;;
            q) break ;;
            *) echo "Invalid choice" ;;
        esac

        echo
        # sleep 2
    done

    # keep shell open
    # exec bash

    # close after 3seconds
    # sleep 3
    exit 0
}

main
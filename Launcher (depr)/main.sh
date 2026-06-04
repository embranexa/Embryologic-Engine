#!/usr/bin/env bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/logger.sh"

source "$SCRIPT_DIR/check_processes.sh"
source "$SCRIPT_DIR/check_devices.sh"
source "$SCRIPT_DIR/start_processes.sh"
source "$SCRIPT_DIR/decomposite_audio.sh"
source "$SCRIPT_DIR/load_audio.sh"

main() {
    clear

    log info "Launcher" "Embra Nexa"
    echo -e "-------------------"
    echo -e "Choose an action:"
    echo -e "1) Start"
    echo -e "2) Stop"
    echo -e "3) Status"
    echo -e "4) Devices"
    echo -e "5) Start w/o Devices"
    echo -e "6) Decomposite Audio"
    echo -e "7) Load Song"
    echo -e "q) Quit"
    echo -e "e) Exit to Terminal"

    while true; do

        read -p "Enter choice: " choice

        case "$choice" in
            1) 
                clean_serial
                connect_processes true
                ;;
            2) close_processes ;;
            3) check_processes "up" ;;
            4) check_devices ;;
            5) connect_processes false ;;
            6) decomposite_audio ;;
            7) load_audio ;;
            q) break ;;
            e) exec bash ;;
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
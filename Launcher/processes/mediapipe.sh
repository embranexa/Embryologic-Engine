#!/usr/bin/env bash

# SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# source "$SCRIPT_DIR/../common.sh"

run_in_terminal() {
    local name="$1"
    local cmd="$2"

    gnome-terminal -- bash -lc "
        echo '=== $name ==='
        source ~/miniconda3/etc/profile.d/conda.sh
        $cmd
        exec bash
    "
}


launch_mediapipe() {
    rm -f /tmp/mediapipe_ready

    run_in_terminal "mediapipe" '
        cd ~/Desktop/Embryologic_Engine/MediaPipe

        conda activate mediapipe

        echo "[MediaPipe] requesting sudo..."
        sudo modprobe v4l2loopback

        echo "[MediaPipe] ready"
        touch /tmp/mediapipe_ready

        python analyze_hands.py --mode td

        exec bash
    '
}

wait_for_mediapipe() {
    log info "SYSTEM" "Waiting for MediaPipe..."

    while [ ! -f /tmp/mediapipe_ready ]; do
        sleep 0.2
    done

    log success "SYSTEM" "MediaPipe ready"
}
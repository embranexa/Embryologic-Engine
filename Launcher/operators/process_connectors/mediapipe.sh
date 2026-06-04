#!/usr/bin/env bash

# rm -f /tmp/mediapipe_ready

gnome-terminal -- bash -lc "
    cd ~/Desktop/Embryologic_Engine/MediaPipe
    source ~/miniconda3/etc/profile.d/conda.sh
    conda activate mediapipe
    sudo modprobe v4l2loopback
    echo '[MediaPipe] ready'
    touch /tmp/mediapipe_ready
    python analyze_hands.py --mode td
    exec bash
"
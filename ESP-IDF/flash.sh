#!/bin/bash
# Usage: ./flash.sh <port> <mode>
set -e

PORT=$1
MODE=$2

PORT="/dev/ttyUSB${PORT_NUM}"

if [ -z "$PORT" ] || [ -z "$MODE" ]; then
    echo "Usage: $0 <port> <mode: local|sending|receiving>"
    exit 1
fi

# Activate ESP-IDF environment
source ~/esp/esp-idf/export.sh

# Set build options based on mode/target
if [ "$MODE" == "local" ]; then
    export MODE_LOCAL=1
elif [ "$MODE" == "sending" ]; then
    export MODE_SENDING=1
elif [ "$MODE" == "receiving" ]; then
    export MODE_RECEIVING=1
else
    echo "Incorrect mode: $MODE"
    echo "Usage: $0 <port> <mode: local|sending|receiving>"
    exit 1
fi

# Optionally set target (uncomment and use as needed)
# idf.py set-target <esp32/esp32c3>

# Build and flash
idf.py -p "$PORT" build flash monitor
# idf.py -p /dev/ttyUSB$PORT build flash monitor

# Tip:Use CMake option()or set()in your CMakeLists.txtto conditionally compile code based on these environment variables.

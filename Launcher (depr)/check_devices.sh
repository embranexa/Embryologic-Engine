#!/usr/bin/env bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/logger.sh"

declare -A DEVICE_CHECK_CMDS=(
    [Webcam]="[[ -e /dev/video0 && -e /dev/video1 ]]"
    [Serial]="ls /dev/ttyUSB* 1>/dev/null 2>&1"
)

check_device() {

    local device="$1"

    if eval "${DEVICE_CHECK_CMDS[$device]}"; then
        log success "Device Monitor" "$device Device: CONNECTED"
        return 0
    else
        log error "Device Monitor" "$device Device: NOT CONNECTED"
        return 1
    fi

}

check_devices() {

    local overall_status=0

    for device in "${!DEVICE_CHECK_CMDS[@]}"; do

        if ! check_device "$device"; then
            overall_status=1
        fi

    done

    return $overall_status
}

clean_serial() {
    (
        source ~/miniconda3/etc/profile.d/conda.sh
        conda activate sensor

        python3 - <<EOF
import serial
ser = serial.Serial("/dev/ttyUSB0", 115200, timeout=0.05)
ser.reset_input_buffer()
ser.reset_output_buffer()
ser.close()
EOF

    ) >/dev/null 2>&1 & # headless
}

# clean_serial
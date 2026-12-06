# Firmware reference (salvaged from Step_Sensor, deleted 2026-12-06)

Step_Sensor (ss_v2, ESP32-C3, never printed) was deprecated in favour of the Unit Sensor. Kept here for reuse:

| Path | What | Reuse for |
|---|---|---|
| `step_sensor/main/step_sensor.cpp` | ESP-IDF insole logger: 16 FSRs through a CD74HC4067, settle + dummy read + averaging, CSV over serial | Scan/calibration ideas, CSV format for the bench |
| `step_sensor/legacy_main/` | Older sender/receiver experiments (ESP-NOW `sender_main.c`, `receiver_main.c`, FSR variants) | Unit → dongle link, receiver firmware on the T-Dongle-S3 |
| `step_sensor/{CMakeLists.txt, flash.sh, workflow.md, sdkconfig}` | Project skeleton using `shared/firmware/components` (sdkconfig is for the C3) | Template for the unit hub / dongle projects (retarget to esp32s3) |
| `step_sensor/Components.txt` | Old component notes | |
| `../host/serial2osc/` | Python bridge: serial in → OSC out | Receiver → TouchDesigner / Reaper until a native path exists |
| `../components/FSR/` | FSR read component | Reference only (distal sensing now via the pod's TLA2528s) |

The ss_v2 schematic + netlist used by `test_blocks.py` are in `shared/pcb/reference/ss_v2/`; the ankle-pod enclosure script in `Unit_Sensor/Enclosure/reference_ankle_pod_v3/`.

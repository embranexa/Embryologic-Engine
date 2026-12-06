# Run progress: wearable Unit Sensor Rev A + carrier without ESP

Plan: `rev_a_run_plan.md`. Branch: `unit-rev-a-wearable` (one commit per milestone, no push). Started 2026-12-06.

## Summary
_(written at the end of the run)_

## Log

### Pre-run
- Docs committed (8c52045).
- **Step_Sensor deleted** at the user's request (c0f6d33). Salvage: `shared/pcb/reference/ss_v2/` (schematic + netlist: `test_blocks.py` still proves the power/USB blocks against it), `shared/firmware/reference/` (insole logger, ESP-NOW sender/receiver experiments, project skeleton), `shared/firmware/host/serial2osc/`, `shared/firmware/components/FSR/`, `Unit_Sensor/Enclosure/reference_ankle_pod_v3/` (build123d ankle-pod enclosure, renders). Dropped: enclosure v1/v2 Blender/gcode, PCBWay exports, KiCad backups, build output. `.gitignore` Step_Sensor lines removed.

### M0. Baseline and archive (done)
- Baseline: `checks.py` 0/0 on all 7 boards; `test_blocks.py` 4/4 MATCH (ss_v2 now from `shared/pcb/reference/`).
- v1 unit boards + generators + REMAINING.md moved with `git mv` to `Unit_Sensor/KiCAD/archive_v1/`. Your untracked files inside them (production/, DFM reports, HQDMF/, fabrication-toolkit-options.json) moved along, still untracked.
- `unit_power.json`, `unit_frontend.json` moved to `interfaces/archive/`. `boards.json` now: carrier, hub_module.
- `checks.py` 0/0 on carrier, hub_module.

# Run plan: wearable Unit Sensor Rev A + console carrier without ESP

2026-12-06. This is the brief for one long autonomous run (Claude, no user intervention) once the user has reviewed the docs. Spec: `Unit_Sensor/unit_board_plan.md` v2. Contracts: `shared/pcb/interfaces/{limb_port,distal_port,imu_socket}.json`. Decisions: `roadmap.md` "Decisions in force" and `shared/feature_status.xlsx` Decisions sheet.

**Progress log:** `shared/docs/rev_a_run_progress.md`. Create it at the start and update it after every milestone: what's done, what's left, every default applied, every deviation. A fresh session must be able to resume from it alone.

## Ground rules

1. **Frozen contracts are frozen.** Never change `limb_port.json`, `distal_port.json` or `imu_socket.json` pins to make a layout easier. If a contract is genuinely wrong, stop that board, log why in the progress file, and carry on with the others.
2. **Everything is generated.** Boards come from Python generators on `hwlib` blocks (★1 MPN/LCSC at the source, ★3 reuse). No hand edits to `.kicad_sch` / `.kicad_pcb`.
3. **After every regeneration:** `checks.py <board>` clean, ERC 0, DRC 0 errors / 0 unconnected / 0 parity (silkscreen cosmetics allowed). A board isn't done until all four hold.
4. **Datasheets before pins.** Every new IC is checked pin by pin against its datasheet in `shared/datasheets/`; anything unverifiable gets a `VERIFY` tag in `datasheet_audit.md` and the run continues.
5. **Never touch user files:** the untracked `production/`, `HQDMF/`, `DFM analysis report*.pdf` and `fabrication-toolkit-options.json` files stay as they are. Old unit boards are archived, not deleted.
6. **KiCad must be closed** while generators run (the user is told this at review). KiCad Python is `/usr/bin/python3`; build123d is `~/miniconda3/envs/cad/bin/python`.
7. **Commits:** _pending the user's answer at review_ (proposed: a new branch `unit-rev-a-wearable`, one commit per milestone, no push).
8. **Stop conditions** (write the reason in the progress file, then end the run): a frozen contract can't be met; a required part has no stocked LCSC option and no fallback in this plan; the same check fails 3 regeneration attempts in a row with no new idea.

## Milestones

### M0. Baseline and archive
- Record `checks.py` and `status_sheet.py` results as they are now.
- Move `Unit_Sensor/KiCAD/{unit_host,unit_power,unit_frontend,loopback,dorsal_pod}` and their generators to `Unit_Sensor/KiCAD/archive_v1/` (`git mv`); remove them from `boards.json`; mark `unit_power.json` / `unit_frontend.json` superseded (already flagged) and move them to `interfaces/archive/`.
- **Done when** `checks.py` runs clean on the remaining boards.

### M1. Parts pass (`parts.csv`)
New rows, each with MPN, LCSC, `jlc_class`, stock + date, footprint, `assembly`:

| Key | Part | Default / fallback |
|---|---|---|
| `U_TLA2528` | TI TLA2528IRTET, WQFN-16 3×3 | Fallback ADS7138 **only after** a datasheet pin + register check |
| `J_SKT_2x12_2.54` | 2x12 2.54 mm female, low-profile (≈ 4-5 mm) | Standard 8.5 mm if no low-profile part is stocked; log the height change |
| `J_HDR_2x12_2.54` | 2x12 2.54 mm male header | Basic/preferred part |
| `J_SKT_1x08_2.54` | existing (8.5 mm) | Keep for the IMU socket |
| `J_HDR_1x08_2.54` | existing | IMU module header (right-angle variant only if the pod CAD needs it) |
| `J_GH-3_SMD` | JST SM03B-GHS-TB | LCSC equivalent |
| `R_200k_0805`, `R_1k_0603`, `C_1nF_0603`, `R_11k_0603`, `R_33k_0603`, `R_100k_0603` (5 % OK for ID) | JLC basic preferred | |

- KiCad symbol/footprint for the TLA2528: use the stock library if present, otherwise build it in `hwlib` from datasheet §6 (pin table) and check it with `test_blocks.py`.
- Stock and LCSC numbers from LCSC/JLC pages (web) or the jlcparts data, dated.
- **Done when** `bom.py --audit` knows every new key and the extended-part count per board is recorded.

### M2. Library: blocks, contract support, checks
- `blocks.py`: `tla2528_adc(addr=...)`, `adc_input_rc`, `imu_socket_gy521`, `imu_module_lsm6dso32` (from `imu_dorsal_pod`), `power_switch_port`, `limb_port_host`; `blocks.csv` rows already exist (status `planned` → `unproven` when generated).
- `interfaces.py`: support `"link": "cable"` (same part both ends, both on F.Cu, pin n to pin n through the cable), and a per-board list of contract pins the host may leave unconnected (for the carrier's empty ESP port on `hub_module`). Extend `checks.py` accordingly.
- `checks.py` rules: TLA2528 ADDR never on a net above 2.1 V (only GND-referenced resistors or 0 Ω to its own DECAP); every CHn reaches its AIN through the input RC; one IMU_INT pull-down per board; I2C pull-ups only on the hub.
- `test_blocks.py` cases for each new block.
- **Done when** `test_blocks.py` passes and `checks.py` is clean on the existing boards.

### M3. Console carrier without ESP
- `gen_carrier.py`: remove `esp32_s3_mini1_core`, SW1-SW3, J11, LED_A / LED_B, the ESP_3V3 jumper + TPs, the `mcu` section; hub socket ESP_DP/DN left unconnected (declared in `boards.json`).
- `gen_carrier_pcb.py`: drop the MINI-1 placement and antenna keep-out; keep the buck pre-route (batch item 1) and the hub-module keep-clear rule; regenerate, place, route, post-route, DRC.
- USB pairs keep 0.19 / 0.13 mm; report skew with `post_route(check_only=True)` (tuning stays a user item).
- Update `carrier/REMAINING.md` and `carrier_mount.json`.
- **Done when** carrier is checks/ERC/DRC clean and the hub module is unchanged (or regenerated identically).

### M4. Unit hub (`Unit_Sensor/KiCAD/unit_hub/`, `tools/gen_unit_hub.py` + `gen_unit_hub_pcb.py`)
- Contents and edges per plan v2 §3. Target ≈ 50 × 35 mm, 2-layer, M2 holes at the corners.
- Edges: limb GH-6 **bottom**, FMG GH-2 **top**; USB-C, GH-3 switch port and PH-2 on enclosure-reachable edges; antenna at an edge with nothing beyond it (the edge facing away from the skin is decided by enclosure orientation: put it on a short edge).
- Pin assignment: reuse the v1 ADC1 choices where they still apply (FMG, VBAT on ADC1); I2C on the same GPIO8/9 pair if free; IMU_INT, AUX_INT on plain GPIOs; nothing loaded on strapping pins 0/3/45/46; `checks.py` MODULES table governs.
- Tier A: NC jumpers + TPs at charger / power path / LDO / POD_3V3. Tier B: VBUS / +BATT / GND wire pads for a COTS charger.
- **Done when** clean (rule 3), every contract pin matches, and the board is no larger than 55 × 40 mm. If it won't fit, log the reason and the size reached.

### M5. Limb pod + IMU module (`Unit_Sensor/KiCAD/unit_pod/`, `imu_module/`)
- Pod per plan v2 §4: GH-6 **top**, 2x12 socket on the front, asymmetric M2 holes (frozen coordinates written into `distal_port.json` as `"holes"` once chosen: the adapters inherit them), IMU socket placed so the module lies over the pod without covering the GH-6 or the screws.
- ADC A ADDR 0 Ω to its DECAP (0x17); ADC B ADDR straight to port pin 24.
- IMU module: GY-521 outline (≈ 21 × 16 mm) and header position so it's a true drop-in for the user's GY-521.
- **Done when** clean, contracts match (`limb_port` module side, `distal_port` host side, `imu_socket` host side), and pod ≤ 40 × 32 mm.

### M6. Adapters (`Unit_Sensor/KiCAD/adapters/`, `tools/gen_adapter.py` + `specs/*.json`)
- One template: outline datum, 2x12 header on the **back** (B.Cu), holes from `distal_port.json`, pin-1 silk, ID resistor footprint.
- `foot_adapter_r.json`: FPC-20 (XUNPU, `J_FPC20_1.0_LCSC`) on the bottom edge; insole map from the v1 `channel_map.json` (archived) re-expressed as FPC pin → CH; pins 7/15 +3V3, 10 GND, 20 NC; 200k per channel; ID 33k.
- `foot_adapter_l.json`: `"mirror": true` (FPC pin k ↔ net of R's pin 21−k); ID 11k. Check that left zone n lands on the same CH as right zone n.
- `surrogate_adapter.json`: per CH an R_top and R_bot 0805 pair + a header pin; +3V3 / GND / SDA / SCL / AUX_INT pins; ID 100k; values spread so every CH reads distinctly (one 10k/10k pot stand-in, two open channels); write `surrogate_expected.json` (expected code per CH at 12 bits, AVDD = 3.3 V).
- **Done when** all three are clean and validated against `distal_port.json` module side.

### M7. Verification, status, docs
- `checks.py` on every board; `status_sheet.py` regenerated with the new boards (`META`, `SEED_MANUAL`, `SEED_ITEMS`, `B`, `ESP`, `MODS`, `GATE` updated for carrier/hub_module/unit_hub/unit_pod/imu_module/adapters; drop v1 unit boards).
- JLC exports (`hwlib/jlc.py`) for every assembled board; `smt_check.py` run; unchecked rotations listed for the user.
- Rewrite `Unit_Sensor/KiCAD/REMAINING.md` (KiCad review list per board, like carrier's).
- `verification_gate.md`, `datasheet_audit.md` (TLA2528 audit), `manual_items.md` (user steps: KiCad review, JLC DFM uploads, stock, purchases).
- Feature sheet: move rows whose boards are generated and clean to `3 Implemented`; update Realized by.
- Roadmap Phase 2/3 ticks.

### M8. Stretch (only if M0-M7 are done): enclosure drafts
- build123d drafts of the hub and pod enclosures from the generated outlines (`*_mount.json` per board, like `carrier_mount.json`): strap slots, GH openings + anchors, USB-C and switch openings, swappable pod end cap. Outputs to `Unit_Sensor/Enclosure/`.

## Defaults for decisions that will come up

| Situation | Default |
|---|---|
| A part exists as basic and extended | Basic |
| No stocked low-profile 2.54 socket | Standard 8.5 mm; log the stack height |
| Hub doesn't fit 50 × 35 | Grow to ≤ 55 × 40; beyond that stop M4 and log |
| Input cap value | 1 nF (C0G/NP0 if basic, else X7R) |
| I2C GPIOs | GPIO8 SDA / GPIO9 SCL unless the MINI-1 table says otherwise |
| Status LEDs | 2 (TX, error) + the charger LED |
| Mounting holes | M2, 2.2 mm drill, 4.5 mm pad keep-out |
| Silkscreen | Board name, rev "A", date, pin 1 marks, GH pin 1, PH +, adapter ID text on adapters |
| Anything else | The option that keeps contracts frozen and parts fewest; log it |

## At the end

Write a summary at the top of the progress file: boards and their check status, extended-part counts, open user items, deviations from this plan. Then stop.

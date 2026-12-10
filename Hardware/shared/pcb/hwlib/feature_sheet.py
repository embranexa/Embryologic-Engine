"""Build Hardware/shared/feature_status.xlsx: what each product must be able to do, how, and how mature it is.

    python3 shared/pcb/hwlib/feature_sheet.py          (from Hardware/; needs openpyxl only, no KiCad)

Companion to pcb_status.xlsx. pcb_status tracks *boards* toward production; this tracks *features* (functional) and
*quality attributes* (non-functional "-ilities") per product, whatever implements them: a circuit, a daughterboard,
firmware, a COTS part, the enclosure.

The workbook is the source of truth once it exists: every row and every value you edit is read back by ID and kept.
The seed below only adds IDs the workbook doesn't have yet (so new seed rows appear, nothing you changed is lost).
Delete a row in the workbook and it stays deleted only if you also remove it here, or mark it "- Dropped".
"""
import os
import sys
from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from status_sheet import (CALC_HDR, FILL, FONT, MAN_HDR, STATUSES, norm, readiness_rules,  # noqa: E402
                          status_rules, style_header)

HERE = os.path.dirname(os.path.abspath(__file__))
HW = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUT = os.path.join(HW, 'shared', 'feature_status.xlsx')

# ---------------------------------------------------------------- vocabularies (dropdowns)
PRODUCTS = ['Shared', 'Battle Console', 'Unit Sensor']
TYPES = ['Feature', 'Quality attribute']
PRIORITY = ['Must', 'Should', 'Could', "Won't (now)"]                     # MoSCoW
TARGET = ['This order', 'Bring-up', 'First show', 'Rev B', 'Later']
IMPL = ['Inline circuit', 'Daughterboard (tier C)', 'COTS bypass (tier B)', 'Cable peripheral', 'Embedded module',
        'COTS part / product', 'Firmware', 'Host software', 'Mobile app', 'Enclosure / mechanical', 'Harness / cabling',
        'Bench fixture', 'Adapter (passive)', 'Process / tooling', 'Design rule', 'TBD']
TIER = ['A', 'B', 'C', '-']
VERIFY = ['Test', 'Demonstration', 'Inspection', 'Analysis']              # IADT (systems engineering)
# Maturity ladder: leading digit drives Readiness; '-' stages are excluded from it
MATURITY = ['0 Proposed', '1 Specified', '2 Designed', '3 Implemented', '4 Reviewed', '5 Built', '6 Bench verified',
            '7 Integrated', '8 Show proven', '- Deferred', '- Dropped']
MAT_PCT = [0, 0.15, 0.30, 0.45, 0.55, 0.65, 0.80, 0.90, 1.0]
MAT_DEF = {
    '0 Proposed': 'Suggested, not yet agreed as a requirement',
    '1 Specified': 'Agreed: what it must do and the chosen approach are written down',
    '2 Designed': 'Schematic / firmware design / CAD sketch / COTS part picked, not finished',
    '3 Implemented': 'PCB routed, code written, CAD complete, harness defined',
    '4 Reviewed': 'Passed paper verification: ERC/DRC/checks.py/JLC DFM, code review, fit check in CAD',
    '5 Built': 'Physically exists: boards in hand, part bought, enclosure printed, firmware flashed',
    '6 Bench verified': 'Meets its acceptance criterion in isolation on the bench',
    '7 Integrated': 'Works inside the full system with everything else running',
    '8 Show proven': 'Survived a rehearsal or performance',
    '- Deferred': 'Wanted, but parked; excluded from readiness',
    '- Dropped': 'No longer wanted; kept for the record',
}

HEAD = ['ID', 'Product', 'Area', 'Feature', 'Type', 'What it must do', 'Priority', 'Target', 'Implementation',
        'Realized by (boards / blocks / code)', 'Tier', 'Maturity', 'Readiness', 'Verify by', 'Acceptance criterion',
        'Verified', 'Depends on', 'Open questions / risks', 'Next action', 'Source', 'Notes']
FORMULA = {'Readiness'}
WIDTH = {'ID': 7, 'Product': 13, 'Area': 12, 'Feature': 30, 'Type': 11, 'What it must do': 50, 'Priority': 9,
         'Target': 11, 'Implementation': 17, 'Realized by (boards / blocks / code)': 32, 'Tier': 5, 'Maturity': 14,
         'Readiness': 10, 'Verify by': 12, 'Acceptance criterion': 40, 'Verified': 10, 'Depends on': 12,
         'Open questions / risks': 42, 'Next action': 42, 'Source': 22, 'Notes': 30}
WRAP = {'Feature', 'What it must do', 'Realized by (boards / blocks / code)', 'Acceptance criterion',
        'Open questions / risks', 'Next action', 'Source', 'Notes'}

F, Q = 'Feature', 'Quality attribute'
T = '⚪ TODO'
NA = '➖ N/A'


def row(i, prod, area, feat, typ, what, pri, tgt, impl, by, tier, mat, vby, acc, dep='', risk='', nxt='', src='',
        notes='', ver=T):
    return dict(zip(HEAD, [i, prod, area, feat, typ, what, pri, tgt, impl, by, tier, mat, None, vby, acc, ver, dep,
                           risk, nxt, src, notes]))


# ---------------------------------------------------------------- seed: Shared
SH = 'Shared'
SEED = [
    row('SH-01', SH, 'Design', 'Testability', Q,
        'Every block can be probed and isolated on the bench: test pad on both sides of every boundary, self-test '
        'firmware, known-answer fixtures.', 'Must', 'This order', 'Design rule',
        'Tier-A jumpers + TPs (Emitter.boundary), loopback board, checks.py "rail has TP" rule', 'A', '3 Implemented',
        'Inspection', 'checks.py: every boundary rail has a TP; every board has a bring-up test written down',
        src='design_principles.md; roadmap Modularity tiers'),
    row('SH-02', SH, 'Design', 'Modularity (blast-radius partitioning)', Q,
        'A failed block costs only that block: isolate (A), bypass with COTS (B) or daughterboard (C), picked by the '
        "block's validation status.", 'Must', 'This order', 'Design rule',
        'unit_power, unit_frontend (C); buck bypass pads (B); NC jumpers everywhere (A). Console hub merged onto the carrier 2026-12-09 (tier A: HUB_3V3 jumper)', '-',
        '3 Implemented', 'Inspection', 'Every unproven block in blocks.csv sits behind tier B or C',
        nxt='After bring-up: mark validated blocks in blocks.csv, merge them inline for Rev B',
        src='design_principles.md ★4; roadmap'),
    row('SH-03', SH, 'Design', 'Manufacturability (JLC turnkey)', Q,
        'Boards order as partial turnkey from JLC: every part has an LCSC number, extended-part count is known, '
        'DFM flags are all understood.', 'Must', 'This order', 'Process / tooling',
        'parts.csv, hwlib/jlc.py, smt_check.py, pcb_status.xlsx', '-', '3 Implemented', 'Inspection',
        'pcb_status: every board Production ready? = READY', dep='',
        risk='Thin stock: SRP7028A, USB2514B, XUNPU FPC, LSM6DSO32', nxt='Finish the pcb_status open items',
        src='pcb_status.xlsx'),
    row('SH-04', SH, 'Design', 'Design reuse across products', Q,
        'One proven block serves every product: same MCU module, USB-C, power and protection blocks, one pin table.',
        'Should', 'This order', 'Design rule', 'hwlib blocks; ESP32-S3-MINI-1 core on carrier and unit_host', '-',
        '3 Implemented', 'Inspection', 'No board carries a one-off copy of a block that exists in hwlib',
        src='design_principles.md ★3'),
    row('SH-05', SH, 'Design', 'Automated design-rule checks', Q,
        'Pin assignments, interface contracts, strapping pins and LCSC presence are checked by script after every '
        'regeneration.', 'Must', 'This order', 'Process / tooling', 'hwlib/checks.py, test_blocks.py, status_sheet.py',
        '-', '6 Bench verified', 'Test', 'checks.py exits 0 on every board in boards.json', ver='🟢 PASS',
        src='design_principles.md ★2'),
    row('SH-06', SH, 'Design', 'Field serviceability', Q,
        'Fixable at a venue with a soldering iron and spares: socketed daughterboards, hand-swappable 0805s for '
        'tuned values, latching standard connectors, COTS stand-ins for custom parts.', 'Should', 'First show',
        'Design rule', 'Daughterboard sockets, 0805 pull-downs, JST-GH/PH, Adafruit LSM6DSO32 fallback', '-',
        '3 Implemented', 'Demonstration', 'Swap a unit_frontend module and a dorsal pod in < 5 min with no tools beyond a screwdriver',
        nxt='Build a show spares kit list (pod, FMG strap, GH cables, dongle, fuse)'),
    row('SH-07', SH, 'Wireless', 'Low-latency unit-to-receiver link (ESP-NOW)', F,
        'Units stream timestamped sensor packets to a receiver over ESP-NOW; one packet format shared by every '
        'sender and receiver.', 'Must', 'Bring-up', 'Firmware', 'shared/firmware/components/espnow_comm', '-',
        '2 Designed', 'Test', 'Packet loss < 1 % at 10 m with 4 units streaming; format versioned',
        risk='Use the factory eFuse MAC (esp_efuse_mac_get_default): the STA MAC randomises per flash and breaks peering',
        nxt='Port espnow_comm to the S3 and define the v1 packet (header, unit ID, seq, timestamp, payload)',
        src='espnow_comm/notes.md; unit_board_plan.md §8'),
    row('SH-08', SH, 'Wireless', 'End-to-end latency budget', Q,
        'Motion to sound/visual fast enough to play as an instrument: radio < 5 ms, sensor-to-host-app < 10 ms, '
        'total motion-to-sound < 20 ms.', 'Must', 'Bring-up', 'Firmware',
        'Unit scan loop, ESP-NOW, receiver USB, host app (TouchDesigner / Reaper)', '-', '1 Specified', 'Test',
        'Measured with a scope or a stomp-to-audio recording: p95 motion-to-sound < 20 ms', dep='SH-07, SH-11',
        nxt='Write the per-stage budget; add a loopback timestamp test to bring-up'),
    row('SH-09', SH, 'Wireless', 'Time sync across units', F,
        'The receiver broadcasts a timing beacon; every unit timestamps against it so streams from 4 units (and the '
        'camera frames) line up.', 'Should', 'First show', 'Firmware', 'Receiver beacon + unit clock offset', '-',
        '1 Specified', 'Test', 'Inter-unit timestamp skew < 1 ms over a 1 h session',
        src='unit_board_plan.md §5.3'),
    row('SH-10', SH, 'Wireless', 'Receiver discovery (beacon-based pairing)', F,
        'Units send to whichever receiver beacon they hear (console or phone-side), so swapping or adding a receiver '
        'needs no reflash. Also lets a spare receiver drop in.', 'Should', 'First show', 'Firmware',
        'Beacon carries receiver MAC + channel; unit stores last receiver in NVS', '-', '0 Proposed', 'Demonstration',
        'Power a unit with only the test receiver on: it streams to it; then only the console: it streams there',
        dep='SH-09, D-01', nxt='Decide D-01 first'),
    row('SH-11', SH, 'Receiver', 'Receiver host interface', F,
        'Receiver presents the stream to the PC and phone in a form the apps read with no driver: USB CDC serial '
        '(simplest) or class-compliant USB-MIDI (direct into Reaper/TidalCycles).', 'Must', 'Bring-up', 'Firmware',
        'Receiver ESP32-S3 native USB (TinyUSB)', '-', '0 Proposed', 'Demonstration',
        'Plug into the PC and an Android phone: data visible with no driver install', dep='D-01, D-03',
        nxt='Decide D-07 (CDC vs MIDI vs both composite)'),
    row('SH-12', SH, 'Receiver', 'Portable receiver (console + phone)', F,
        'The pre-show check uses the same radio path as the show: a receiver that works on the console and on the '
        'phone, not simultaneously.', 'Must', 'First show', 'TBD',
        'D-01 options: embedded carrier ESP + test dongle / one dongle for both / BLE direct to phone', '-',
        '1 Specified', 'Demonstration', 'Check all 4 units from the phone, then perform from the console, without reflashing anything',
        dep='D-01, D-03', src='upgrades.md (mobile endpoint + ESP dongle)'),
    row('SH-13', SH, 'Diagnostics', 'Status / health protocol', F,
        'Every device reports online sub-units, battery, sensor readings, firmware + hardware version and faults, '
        'so the console, phone and USB serial all show the same health picture.', 'Must', 'First show', 'Firmware',
        'Status packet type in espnow_comm; unit boot sanity check', '-', '1 Specified', 'Demonstration',
        'Unplug the dorsal pod: the phone shows "IMU offline" for that unit within 2 s', dep='SH-07',
        src='upgrades.md; unit_board_plan.md §3.4'),
    row('SH-14', SH, 'Firmware', 'Firmware update without opening anything', F,
        'Update firmware on every ESP with the enclosure closed: USB-C at minimum, OTA over Wi-Fi once units are '
        'sealed.', 'Should', 'Rev B', 'Firmware', 'Native USB on every board; OTA partition table', '-', '1 Specified',
        'Demonstration', 'Flash all 4 units and the receiver in < 10 min with enclosures closed',
        nxt='Pick a partition table with OTA slots now (8 MB flash on MINI-1N8) so OTA can come later'),
    row('SH-15', SH, 'Design', 'Version identification', Q,
        'Every board and binary is identifiable: rev on silkscreen, firmware reports git hash + HW rev at boot and '
        'in the status packet.', 'Should', 'This order', 'Firmware', 'Silkscreen rev text; build-time git hash', '-',
        '1 Specified', 'Inspection', 'Status packet carries fw hash + hw rev; silkscreen shows rev on every board'),
    row('SH-16', SH, 'Design', 'ESD and reverse-connection protection', Q,
        'Every user-facing port survives ESD and wrong plugging: USBLC6 on USB, reverse-polarity FET + TVS on 12 V, '
        'keyed latching connectors elsewhere.', 'Must', 'This order', 'Inline circuit',
        'usb_c, usb_a_port_protected, p12_input_protection blocks', 'A', '3 Implemented', 'Inspection',
        'Every external connector has a protection part or is keyed; reviewed in the verification gate'),
    row('SH-17', SH, 'Wireless', 'RF robustness at venues', Q,
        'Link keeps working in a crowded 2.4 GHz room: fixed ESP-NOW channel chosen at setup, antennas clear of '
        'metal and bodies.', 'Should', 'First show', 'Firmware', 'Channel in NVS profile + receiver config; antenna keep-outs', '-',
        '0 Proposed', 'Test', 'Loss < 1 % with phones and venue Wi-Fi active; channel changeable from the phone',
        nxt='Add a channel field to the profile and the beacon'),
    row('SH-18', SH, 'Mechanical', 'Ruggedness (stage handling)', Q,
        'Survives transport, sweat, stomps and cable tugs: latching connectors, strain relief, nothing loose inside.',
        'Must', 'First show', 'Enclosure / mechanical', 'JST-GH latching cables, silicone wire, printed strain reliefs', '-',
        '1 Specified', 'Demonstration', 'A full rehearsal plus a transport cycle with no intermittent connection',
        src='unit_board_plan.md §6'),
]

# ---------------------------------------------------------------- seed: Battle Console
BC = 'Battle Console'
SEED += [
    row('BC-01', BC, 'Power', '12 V input with protection', F,
        'One 12 V >= 3 A brick powers the whole console through a fuse, reverse-polarity P-FET, zener and TVS.',
        'Must', 'This order', 'Inline circuit', 'carrier: J1 barrel, p12_input_protection', 'A', '3 Implemented',
        'Test', 'Reversed 12 V draws no current; 12 V present LED lights', src='carrier/REMAINING.md'),
    row('BC-02', BC, 'Power', '12 V to 5 V buck converter', F,
        'TPS565208 makes 5 V for six USB-A ports and the hub; a COTS module can take over through wire pads.',
        'Must', 'This order', 'Inline circuit', 'carrier: buck_5v_tps565208 + JP in/out + bypass pads', 'B',
        '3 Implemented', 'Test', '5.0 V ±5 % at 3 A, ripple < 50 mV, no thermal shutdown in the closed chassis',
        risk='Layout: input-cap / IC / inductor loop not yet tight (REMAINING #4)',
        nxt='KiCad review: tighten the loop to TPS565208 §10.2', src='roadmap D5'),
    row('BC-03', BC, 'Power', '3.3 V rail', F, 'AMS1117-3.3 from 5 V for the ESP and hub module.', 'Must', 'This order',
        'Inline circuit', 'carrier: ldo_ams1117', 'A', '3 Implemented', 'Test', '3.3 V ±3 % at full hub + ESP load',
        src='roadmap D4'),
    row('BC-04', BC, 'Power', '12 V distribution (screen + aux)', F,
        'Feeds 12 V to the eDP driver board and a spare barrel output (second screen / ring light).', 'Must',
        'This order', 'Inline circuit', 'carrier: J2 12V OUT eDP, J3 12V OUT AUX', 'A', '3 Implemented', 'Test',
        'Screen runs from J2 with the buck under full USB load'),
    row('BC-05', BC, 'USB', 'Multi-TT USB hub', F,
        'Two cascaded USB2514B (multi-TT) so several full-speed devices (units\' receiver, webcam, keyboard) get '
        'their own transaction translators and don\'t starve each other.', 'Must', 'This order',
        'Inline circuit', 'carrier rev 0.5: 2x USB2514B on the carrier (hub module archived), HUB_3V3 behind a tier-A jumper', 'A', '3 Implemented', 'Test',
        'All 7 ports enumerate; webcam 1080p + receiver stream together with no drops',
        risk='rev 0.5 pairs are a draft autoroute; crystal CL verified 20 pF', nxt='Hand-route the 9 pairs in KiCad',
        src='battle-console decisions; carrier/REMAINING.md'),
    row('BC-06', BC, 'USB', 'Self-powered USB-A ports', F,
        'Seven USB-A ports (5 rear + 2 internal, mid-mount) with 5 V from the buck, a PTC fuse and ESD each, so a shorted peripheral doesn\'t take down '
        'the rest.', 'Must', 'This order', 'Inline circuit', 'carrier: 7x usb_a_port_protected', 'A', '3 Implemented',
        'Test', 'Shorting one port trips only its PTC; others stay up'),
    row('BC-07', BC, 'Power', 'No power drawn from or fed to the PC', F,
        'The console runs from its own 12 V: the PC\'s USB VBUS only tells the hub the PC is connected and never '
        'joins +5 V, so there\'s no back-feed into the motherboard and no load on its 10 W port.', 'Must',
        'This order', 'Inline circuit', 'carrier: HOST_VBUS -> hub VBUS_DET only (100k/100k)', 'A', '3 Implemented',
        'Test', 'With the PC off, 12 V on: 0 mA into the PC USB port; with 12 V off, PC sees no device',
        notes='Read as "cut off power from mobo". If you meant a switch that cuts the PC\'s power, say so: that is a different feature',
        src='gen_carrier.py host section'),
    row('BC-08', BC, 'USB', 'Embedded receiver (ESP32 on carrier)', F,
        'ESP32-S3-MINI-1 on its own hub port receives ESP-NOW from the units and passes it to the PC over USB.',
        'Should', 'This order', 'Embedded module', 'carrier: esp32_s3_mini1_core on hub B, JP ESP_3V3, SW1 EN gate', 'A',
        '3 Implemented', 'Test', 'Receives 4 units at 10 m through the closed lid with < 1 % loss', dep='D-01',
        risk='Antenna sits inside the case; may be redundant if D-01 picks a single dongle',
        nxt='Decide D-01. If dongle wins: mark U1 DNP (ESP_3V3 jumper already isolates it, no re-layout)'),
    row('BC-09', BC, 'Setup', 'Single umbilical to the PC', F,
        'One 5 m sleeved loom (12 V, video, USB) between floor and console; the only cable run at setup.', 'Must',
        'First show', 'Harness / cabling', '18 AWG silicone 12 V + HDMI/DP + USB in Techflex', '-', '1 Specified',
        'Demonstration', 'Console live from cold in < 2 min with one cable run', src='Lapdock manual §1.2'),
    row('BC-10', BC, 'Setup', 'Quick-connect port bay', F,
        'Umbilical plugs mate in one action at a labelled, recessed bay (gang plug or colour-coded ports); can\'t be '
        'plugged wrong in the dark.', 'Could', 'Later', 'Enclosure / mechanical', 'Printed shroud for DP + USB + barrel',
        '-', '0 Proposed', 'Demonstration', 'A second person connects the console correctly first time with no instructions',
        src='legacy/Modular lapdock v1 spec.md (gang plug)'),
    row('BC-11', BC, 'Display', '15.6" display', F, '1080p eDP panel + driver board, 12 V from the carrier.', 'Must',
        'First show', 'COTS part / product', 'LP156WF4 + driver board', '-', '1 Specified', 'Demonstration',
        'Panel runs from the carrier 12 V with the lid at any angle', notes='Set to 5 Built if already in hand',
        src='Lapdock manual §1.1'),
    row('BC-12', BC, 'Input', 'Integrated keyboard', F, 'Low-profile keyboard retained in the lower deck.', 'Must',
        'First show', 'COTS part / product', 'Keyboard 285 x 120 x 20 mm, printed retaining brackets', '-',
        '1 Specified', 'Inspection', 'Keyboard fits and is retained in the lower compartment',
        src='chassis/measurements.md'),
    row('BC-13', BC, 'Camera', 'Webcam for hand/pose tracking', F,
        'Removable 1080p UVC webcam on a magnetic lid mount, feeding MediaPipe.', 'Should', 'First show',
        'COTS part / product', 'UVC module + printed magnetic mount', '-', '1 Specified', 'Demonstration',
        'Mount holds through transport; MediaPipe gets 30 fps through the hub', src='Lapdock manual §1.1'),
    row('BC-14', BC, 'Mechanical', 'Clamshell chassis', F,
        'Polycarbonate + PETG clamshell: friction hinges, handle, kickstand; lid protects the screen in transit.',
        'Must', 'First show', 'Enclosure / mechanical', 'chassis/build_lower.py (build123d), PETG corner blocks', '-',
        '2 Designed', 'Inspection', 'CAD fit of carrier + hub stack (≈ 12 mm) in the 25 mm compartment',
        risk='build123d .venv broken: chassis fit not re-run since the hub split', nxt='Recreate the Battle Console .venv',
        src='roadmap Phase 2 mechanical'),
    row('BC-15', BC, 'Mechanical', 'Thermal headroom in a closed chassis', Q,
        'Buck, LDO and hubs stay within limits with the lid closed on a hot stage.', 'Should', 'First show',
        'Enclosure / mechanical', 'Copper pours; AMS1117 SOT-223 tab; vents if needed', '-', '0 Proposed', 'Analysis',
        'Worst-case dissipation computed; < 60 °C case temperature after 1 h at full load',
        nxt='Estimate: AMS1117 at (5-3.3) V x hub+ESP current'),
    row('BC-16', BC, 'Diagnostics', 'Console status LEDs', F,
        'At a glance: 12 V present, packet received, link lost.', 'Should', 'This order', 'Inline circuit',
        'carrier: red 12 V LED, blue RX (GPIO5), yellow link-lost (GPIO6)', 'A', '3 Implemented', 'Demonstration',
        'LEDs visible from the playing position', notes='Visible only if the case has a window or light pipe'),
    row('BC-17', BC, 'Diagnostics', 'On-console status display', F,
        'Small OLED on the expansion header showing each unit online / battery / link quality during the show, '
        'so a phone isn\'t needed on stage.', 'Could', 'Later', 'COTS part / product',
        'carrier J11 expansion (I2C on EXP_A/EXP_B) + 0.96" SSD1306', '-', '0 Proposed', 'Demonstration',
        'All 4 units\' battery and link visible from the playing position', dep='BC-08, SH-13'),
    row('BC-18', BC, 'Power', 'ESP hardware power gate', F,
        'A switch holds the carrier ESP in reset (~0 mA) when it isn\'t wanted.', 'Could', 'This order',
        'Inline circuit', 'carrier: SW1 (PCM12) on EN', 'A', '3 Implemented', 'Test', 'SW1 off: ESP not enumerated',
        dep='D-01'),
]

# ---------------------------------------------------------------- seed: Unit Sensor
US = 'Unit Sensor'
SEED += [
    row('US-01', US, 'Power', 'LiPo charging over USB-C', F,
        'Charge the cell from any USB-C charger; run while charging; USB never back-feeds the cell.', 'Must',
        'This order', 'Daughterboard (tier C)', 'unit_power: MCP73831 (370 mA) + AN1149 power path', 'C',
        '3 Implemented', 'Test', 'Charges an 820 mAh cell to 4.2 V; switchover on plug/unplug without brown-out',
        src='unit_board_plan.md §7'),
    row('US-02', US, 'Power', '3.3 V regulation', F, 'AP2112K-3.3 from VSYS (LiPo or USB), enabled by the power switch.',
        'Must', 'This order', 'Daughterboard (tier C)', 'unit_power: AP2112K-3.3', 'C', '3 Implemented', 'Test',
        '3.3 V ±3 % down to 3.5 V battery during radio bursts'),
    row('US-03', US, 'Power', 'Battery monitoring', F,
        'Battery voltage measured and reported as % in the status packet.', 'Must', 'Bring-up', 'Inline circuit',
        'unit_host: battery_divider on GPIO4 (ADC1); firmware SoC curve', 'A', '3 Implemented', 'Test',
        'Reported % within 10 % of a coulomb-counted reference', dep='SH-13',
        risk='Divider draws ~21 µA always; fine unless standby matters'),
    row('US-04', US, 'Power', 'On/off switch on the enclosure surface', F,
        'Power switch reachable on the outside of the enclosure. The PCB exposes a small latching port; a COTS '
        'panel switch wires to it. The switch only drives LDO_EN (µA), so any small switch works, and charging '
        'still works with it off.', 'Must', 'Rev B', 'COTS part / product',
        'Today: SW1 PCM12 board-edge SPDT (VSYS / LDO_EN / GND). Proposed: GH-3 port in parallel footprint', 'A',
        '0 Proposed', 'Demonstration', 'Unit turns on/off from the enclosure with gloves on; off draws < 10 µA',
        dep='D-02, US-19',
        risk='SPDT keeps LDO_EN driven both ways; an SPST panel switch needs a 100k pull-down on LDO_EN',
        nxt='Decide D-02: add the GH-3 port to the Rev A host before ordering, or only in Rev B'),
    row('US-05', US, 'Sensing', 'Distal array (16 channels)', F,
        '16-channel mux with a firmware-switched pull-down (7 values + off) and unity buffer: reads FSRs, bend '
        'sensors and pots on any channel.', 'Must', 'This order', 'Daughterboard (tier C)',
        'unit_frontend: CD74HC4067, R 10k/47k/220k on PD_A-C, MCP6001, distal_mux_read', 'C', '3 Implemented', 'Test',
        'Loopback self-test: all 16 channels x every pull-down within ±3 % of loopback_expected.json',
        src='unit_board_plan.md §3.2'),
    row('US-06', US, 'Sensing', 'Distal adapter: insole direct', F,
        'COTS 16-zone insole FPC tail plugs straight into the 20-pin connector; zone order is a firmware table.',
        'Must', 'This order', 'Inline circuit', 'unit_frontend J2 (XUNPU double-sided FPC), channel_map.json', '-',
        '3 Implemented', 'Test', 'Pressing each insole zone moves exactly its mapped channel',
        risk='Tail orientation unconfirmed (double-sided part tolerates either side)', src='roadmap D1'),
    row('US-07', US, 'Sensing', 'Distal adapter: glove breakout', F,
        'Small resistor-less board that collects glove sensor wires onto the 20-pin distal pinout.', 'Should',
        'Rev B', 'Cable peripheral', 'Glove breakout (not designed)', '-', '0 Proposed', 'Test',
        'Glove plugs in; all 10 channels read through the same front end', dep='US-08, US-09'),
    row('US-08', US, 'Sensing', 'Finger flexion sensing', F,
        '5 fingers per hand: resistive bend sensors (2-wire) or draw-wire pots (3-wire); the front end takes either.',
        'Should', 'Rev B', 'COTS part / product', 'Bend sensor or string pot (undecided)', '-', '1 Specified', 'Test',
        'Full fist to open hand spans > 50 % of ADC range on every finger', dep='D-05',
        src='unit_board_plan.md §10.1'),
    row('US-09', US, 'Sensing', 'Fingertip pressure', F, '5 fingertip FSRs per hand into the distal array.', 'Should',
        'Rev B', 'COTS part / product', 'Thin-film FSRs on the glove', '-', '1 Specified', 'Test',
        'Light tap (≈ 50 g) distinguishable from rest on every fingertip'),
    row('US-10', US, 'Sensing', 'Force myography (muscle flex)', F,
        'One FSR under a strap on bicep / quad, detachable.', 'Should', 'This order', 'Cable peripheral',
        'unit_host: fmg_channel (GH-2 + 0805 pull-down, GPIO2 ADC1); FSR strap', 'A', '3 Implemented', 'Test',
        'Flex vs relax separates by > 20 % of range across a 30 min session', src='unit_board_plan.md §1'),
    row('US-11', US, 'Sensing', 'IMU: orientation + strike detection', F,
        '±32 g 6-DoF IMU on the back of hand / top of foot, FIFO at 250-500 Hz, interrupt-driven.', 'Must',
        'This order', 'Cable peripheral', 'dorsal_pod: LSM6DSO32 on GH-6, imu_dorsal_pod, i2c_pullups', '-',
        '3 Implemented', 'Test', 'Stomp peak not clipped; orientation drift < 2°/min after fusion',
        risk='LSM6DSO32 stock (12 at JLC Oct 2026); INT1 must not be high at power-up (I3C latch)',
        src='unit_board_plan.md §6'),
    row('US-12', US, 'Marker', 'IR world-space marker', F,
        'Each unit visible to the stereo IR cameras: passive retroreflective patch first, active strobed 850 nm '
        'sphere in the dorsal pod if needed.', 'Should', 'First show', 'Cable peripheral',
        'Passive patch; ir_led_driver DNP on host + LED footprint DNP on pod + reserved GH-6 line', '-', '1 Specified',
        'Test', 'Marker tracked > 95 % of frames during a scripted routine; occlusions bridged by IMU',
        dep='D-04', nxt='Occlusion test with a worn patch', src='unit_board_plan.md §5'),
    row('US-13', US, 'Marker', 'Strobe sync + per-unit time slot', F,
        'Active marker pulses only during camera exposure, each unit in its own slot, locked to the receiver beacon.',
        'Could', 'Later', 'Firmware', 'IR_GATE GPIO10; slot from NVS profile', '-', '1 Specified', 'Test',
        'Cameras identify all 4 units by slot with no IMU matching', dep='US-12, SH-09', src='unit_board_plan.md §5.3'),
    row('US-14', US, 'Firmware', 'One binary, per-unit profile', F,
        'All 4 units run the same firmware; side/limb, channel map, pull-downs, IMU remap, network ID and calibration '
        'live in NVS.', 'Must', 'Bring-up', 'Firmware', 'NVS profile written over USB', '-', '1 Specified',
        'Demonstration', 'Re-profile a foot unit as a hand unit over USB with no reflash', src='unit_board_plan.md §3.4'),
    row('US-15', US, 'Diagnostics', 'Boot sanity check + sub-unit detection', F,
        'At boot and continuously: detect whether pod, FMG and distal transducer are attached and match the profile; '
        'report online sub-units.', 'Must', 'First show', 'Firmware',
        'IMU WHO_AM_I, floating-channel detection, ID pin (DNP pull-up reserved)', '-', '1 Specified', 'Test',
        'Unplugging any sub-unit is reported within 2 s', dep='SH-13', src='upgrades.md; unit_board_plan.md §3.4'),
    row('US-16', US, 'Test', 'Bench self-test with loopback', F,
        'Known resistors on every distal channel exercise all pull-down settings and the pot case.', 'Must',
        'Bring-up', 'Bench fixture', 'loopback board + loopback_expected.json + self-test firmware', '-',
        '3 Implemented', 'Test', 'Self-test passes on a good board and names the channel on a fault',
        src='unit_board_plan.md §3.5'),
    row('US-17', US, 'Power', 'Sensor rail power gating', F,
        '3V3_SNS (distal + FMG) is on only during a scan and off through boot.', 'Should', 'This order',
        'Daughterboard (tier C)', 'unit_frontend: AO3401A, SNS_EN active-low, 100k pull-up', 'C', '3 Implemented',
        'Test', 'Rail off at boot and between scans; on within the settling budget'),
    row('US-18', US, 'Wireless', 'Talks to two receivers (not simultaneously)', F,
        'Streams to the console receiver at the show and to the test receiver plugged into the phone for '
        'pre-performance checks.', 'Must', 'First show', 'Firmware', 'Beacon discovery (SH-10) or two stored peers', '-',
        '0 Proposed', 'Demonstration', 'Same unit, no reflash: phone check, then console performance',
        dep='D-01, SH-10', src='upgrades.md'),
    row('US-19', US, 'Mechanical', 'Wearable enclosure + strap mount', F,
        'Wrist/ankle enclosure holding PCB + LiPo, with USB-C, power switch and connectors reachable from outside.',
        'Must', 'Rev B', 'Enclosure / mechanical', 'PETG print, strap slots', '-', '0 Proposed', 'Demonstration',
        'Worn through a full routine without shifting; all ports reachable', dep='US-20'),
    row('US-20', US, 'Design', 'Rev B single wearable PCB', F,
        'Merge host + power + front end into one board with the same connectors and pinout, after Rev A bring-up.',
        'Must', 'Rev B', 'Inline circuit', 'gen_unit.py Rev B', 'A', '0 Proposed', 'Inspection',
        'Same connector set and pinout as Rev A; tier-A jumpers at old boundaries', src='unit_board_plan.md §2.1'),
    row('US-21', US, 'Power', 'Battery runtime ≥ a show + margin', Q,
        'Lasts a full show (setup, soundcheck, set) on one charge.', 'Must', 'First show', 'COTS part / product',
        'Cell size per limb (820 mAh LP653042 on feet; hand cell TBD)', '-', '0 Proposed', 'Analysis',
        'Power budget shows ≥ 4 h at full rate; confirmed by a rundown test', dep='D-06',
        nxt='Measure current at full scan + radio on Rev A, then size the hand cell'),
    row('US-22', US, 'Diagnostics', 'Low-battery warning', F,
        'Warns the console and phone well before shutdown (e.g. 20 % and 10 %).', 'Should', 'First show', 'Firmware',
        'Status packet battery field + LED blink', '-', '0 Proposed', 'Demonstration',
        'Warning appears ≥ 20 min before brown-out', dep='US-03'),
    row('US-23', US, 'Wireless', 'Auto-connect and recover', F,
        'After power-on, reboot or RF dropout the unit resumes streaming on its own, no PC or phone action.', 'Must',
        'First show', 'Firmware', 'Beacon listen + retry loop', '-', '0 Proposed', 'Test',
        'Power-cycle a unit mid-stream: data resumes < 2 s after boot', dep='SH-10'),
    row('US-24', US, 'Power', 'Sleep and wake on motion', F,
        'Idle unit drops to deep sleep; IMU wake-on-motion or button brings it back, saving the cell between soundcheck and set.',
        'Could', 'Later', 'Firmware', 'LSM6DSO32 wake-up interrupt on IMU_INT', '-', '0 Proposed', 'Test',
        'Sleep current < 1 mA; wakes on a shake in < 1 s', risk='IMU_INT has a 10k pull-down; check wake polarity'),
    row('US-25', US, 'Setup', 'Quick calibration', F,
        'One-step tare / range calibration of insoles, FMG and IMU bias, triggered from the console or phone.',
        'Should', 'First show', 'Firmware', 'Calibration command over ESP-NOW; results to NVS', '-', '0 Proposed',
        'Demonstration', 'All 4 units calibrated in < 1 min', dep='SH-12'),
    row('US-26', US, 'Setup', 'Unit identification when donning', F,
        'Each unit visibly marked L/R hand/foot (colour + label) and blinks its ID on request, so units go on the right limb fast.',
        'Could', 'First show', 'Enclosure / mechanical', 'Coloured enclosure / label + status LED blink', '-', '0 Proposed',
        'Demonstration', 'Units donned correctly in < 2 min by someone else'),
    row('US-27', US, 'Sensing', 'Sample rate targets', Q,
        'IMU 250-500 Hz; full 16-channel distal scan ≥ 100 Hz; FMG ≥ 100 Hz.', 'Must', 'Bring-up', 'Firmware',
        'Scan loop + settling delay tuning', '-', '1 Specified', 'Test', 'Rates met with radio streaming',
        dep='SH-08', src='unit_board_plan.md §8'),
    row('US-28', US, 'Mechanical', 'Wear comfort + weight', Q,
        'Light and low enough not to change how you move.', 'Should', 'Rev B', 'Enclosure / mechanical',
        'Board + cell + enclosure mass budget', '-', '0 Proposed', 'Inspection', '< 60 g per unit, < 15 mm tall',
        dep='US-19, US-21'),
    row('US-29', US, 'Wireless', 'Antenna clear of the body', Q,
        'Antenna faces away from skin with no metal nearby, so range holds when worn.', 'Should', 'Rev B',
        'Enclosure / mechanical', 'Antenna at enclosure edge, keep-out in Rev B layout', '-', '0 Proposed', 'Test',
        'Loss < 1 % at 10 m when worn, any orientation'),
    row('US-30', US, 'Feedback', 'Haptic cue (click / confirmation)', F,
        'Small vibration motor so the console can send a beat, count-in or "calibrated" cue to the performer.',
        'Could', 'Rev B', 'Inline circuit', 'Spare GPIO + DNP motor driver footprint (AO3400A-class)', 'A',
        '0 Proposed', 'Demonstration', 'Cue felt within 20 ms of the console sending it',
        nxt='Reserve a GPIO and a DNP footprint in Rev B'),
]

# ---------------------------------------------------------------- decisions
DHEAD = ['ID', 'Decision', 'Options', 'Recommendation', 'Affects', 'Status', 'Decided (date / by)', 'Notes']
DSEED = [
    ('D-01', 'Receiver architecture: embedded carrier ESP vs one portable dongle',
     'A) Keep the carrier ESP + a second ESP dongle for the phone (two receivers; units must reach both).\n'
     'B) One USB ESP32-S3 dongle (USB-C, + USB-A adapter): rear USB-A port on the console at the show, phone at the '
     'check. Carrier ESP left DNP.\n'
     'C) No phone receiver: units serve BLE diagnostics straight to the phone.',
     'B. One receiver means one firmware target and one peer, and the pre-show check tests the exact radio used on '
     'stage. A dongle in a rear port sits outside the case, so reception is likely better than the embedded antenna. '
     'No re-layout needed: the carrier ESP is already behind its own jumper (ESP_3V3) and hub port, so it can stay '
     'as a populated backup or go DNP. A COTS S3 dongle needs no new PCB. Keep C in mind if the phone is an iPhone (D-03).',
     'BC-08, BC-18, SH-10, SH-11, SH-12, US-18', 'Decided', '2026-12-06 / user: B (one dongle)', 'Carry a spare dongle in the show kit (SH-06)'),
    ('D-02', 'Unit on/off switch: enclosure-mounted, and when',
     'A) Rev A: add a GH-3 port (VSYS / LDO_EN / GND) beside SW1, either fitted; panel SPDT wires to it.\n'
     'B) Rev B only: keep SW1 on Rev A, design the port into the wearable board.\n'
     'Switch type: SPDT (no extra parts) or SPST + 100k pull-down on LDO_EN.',
     'B with an SPDT panel switch. Rev A is a bench board with no enclosure, so the port only matters on Rev B; '
     'adding a part now reopens the routed host layout and the DFM run. SPDT keeps LDO_EN driven both ways, so no '
     'pull-down change.', 'US-04, US-19, US-20', 'Open', '', ''),
    ('D-03', 'Phone platform for the mobile endpoint', 'Android (USB OTG serial works)\niOS (no USB serial without '
     'MFi: needs BLE)', 'Tell me which phone; it decides whether D-01 B works on the phone over USB.',
     'D-01, SH-11, SH-12', 'Decided', '2026-12-06 / user: Android', 'upgrades.md'),
    ('D-04', 'World-space marker: passive vs active', 'Passive retroreflective patch + ring illuminators\nActive strobed '
     '850 nm diffused sphere in the dorsal pod', 'Passive first (agreed); switch if blob identity or stage light fails.',
     'US-12, US-13', 'Decided', '2026-12-04 (plan §5.4)', 'Reserved line + DNP driver keep active open'),
    ('D-05', 'Finger flexion transducer', 'Resistive bend sensor (2-wire)\nDraw-wire string pot (3-wire)',
     'Defer: the front end supports both.', 'US-07, US-08', 'Open', '', 'unit_board_plan.md §10.1'),
    ('D-06', 'Hand battery capacity', 'Same 820 mAh as feet\nSmaller cell for weight',
     'Measure Rev A current first (US-21), then size.', 'US-21, US-28', 'Open', '', ''),
    ('D-07', 'Receiver → PC/phone interface', 'USB CDC serial\nClass-compliant USB-MIDI\nComposite CDC + MIDI',
     'Composite: CDC for diagnostics and full-rate data into TouchDesigner, MIDI for zero-config use in Reaper / '
     'TidalCycles.', 'SH-11', 'Open', '', ''),
]


# ---------------------------------------------------------------- workbook io
def read_sheet(wb, name, key='ID'):
    """[{header: value}] for every non-empty row of a sheet, in order."""
    if name not in wb.sheetnames:
        return None
    ws = wb[name]
    hdr = [ws.cell(1, c).value for c in range(1, ws.max_column + 1)]
    out = []
    for r in range(2, ws.max_row + 1):
        rec = {h: ws.cell(r, c + 1).value for c, h in enumerate(hdr) if h}
        if rec.get(key):
            out.append(rec)
    return out


def merge(prev, seed, key='ID'):
    """Workbook rows win (order and values); seed rows whose ID isn't there yet are appended."""
    if prev is None:
        return seed
    have = {r[key] for r in prev}
    return prev + [s for s in seed if s[key] not in have]


def body_style(ws, r, ncol, wrap_cols, center_cols=()):
    for c in range(1, ncol + 1):
        cell = ws.cell(r, c)
        cell.font = Font(name=FONT, size=10, bold=(c == 1))
        cell.alignment = Alignment(vertical='top', wrap_text=c in wrap_cols, horizontal='center' if c in center_cols else None)


def dropdown(ws, values, rng):
    dv = DataValidation(type='list', formula1='"' + ','.join(values) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    dv.add(rng)


N_ROWS = 400                                        # rows covered by dropdowns, formats and summary formulas


def build(rows, decisions):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Features'
    col = {h: i + 1 for i, h in enumerate(HEAD)}
    L = lambda h: get_column_letter(col[h])
    for h, c in col.items():
        ws.cell(1, c, h)
    style_header(ws, 1, len(HEAD), [CALC_HDR if h in FORMULA else MAN_HDR for h in HEAD])

    order = {p: i for i, p in enumerate(PRODUCTS)}
    rows = sorted(rows, key=lambda r: (order.get(r.get('Product'), 99), str(r.get('ID'))))
    mat = L('Maturity')
    pct = ','.join(f'{p:g}' for p in MAT_PCT)
    wrap = {col[h] for h in WRAP}
    center = {col[h] for h in ('Priority', 'Tier', 'Readiness', 'Verified', 'Verify by', 'Target')}
    last_prod = None
    band = PatternFill('solid', fgColor='F2F2F2')
    for i, rec in enumerate(rows):
        r = i + 2
        for h in HEAD:
            if h in FORMULA:
                continue
            v = rec.get(h)
            ws.cell(r, col[h], norm(v) if h == 'Verified' else v)
        ws.cell(r, col['Readiness'],
                f'=IF(ISNUMBER(VALUE(LEFT({mat}{r},1))),CHOOSE(VALUE(LEFT({mat}{r},1))+1,{pct}),"")')
        ws.cell(r, col['Readiness']).number_format = '0%'
        body_style(ws, r, len(HEAD), wrap, center)
        if rec.get('Product') != last_prod and last_prod is not None:   # rule line between products
            for c in range(1, len(HEAD) + 1):
                ws.cell(r, c).border = Border(top=Side(style='thin', color='999999'))
        last_prod = rec.get('Product')
        if rec.get('Type') == Q:
            ws.cell(r, col['Type']).fill = band
    last = len(rows) + 1

    rr = lambda h: f'{L(h)}2:{L(h)}{N_ROWS}'
    dropdown(ws, PRODUCTS, rr('Product'))
    dropdown(ws, TYPES, rr('Type'))
    dropdown(ws, PRIORITY, rr('Priority'))
    dropdown(ws, TARGET, rr('Target'))
    dropdown(ws, IMPL, rr('Implementation'))
    dropdown(ws, TIER, rr('Tier'))
    dropdown(ws, MATURITY, rr('Maturity'))
    dropdown(ws, VERIFY, rr('Verify by'))
    dropdown(ws, STATUSES, rr('Verified'))
    readiness_rules(ws, rr('Readiness'))
    status_rules(ws, rr('Verified'))
    pr = rr('Priority')
    tl = f'{L("Priority")}2'
    for word, fill, bold in (('Must', 'F8CBAD', True), ('Should', 'FFE699', False), ('Could', 'DDEBF7', False),
                             ("Won't", 'EDEDED', False)):
        ws.conditional_formatting.add(pr, FormulaRule(formula=[f'LEFT({tl},{len(word)})="{word}"'],
                                                      fill=PatternFill('solid', fgColor=fill),
                                                      font=Font(name=FONT, size=10, bold=bold)))
    full = f'A2:{get_column_letter(len(HEAD))}{N_ROWS}'
    ws.conditional_formatting.add(full, FormulaRule(formula=[f'LEFT(${mat}2,1)="-"'],
                                                    font=Font(name=FONT, size=10, color='999999', italic=True)))
    for h, c in col.items():
        ws.column_dimensions[get_column_letter(c)].width = WIDTH.get(h, 12)
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = 'E2'
    ws.auto_filter.ref = f'A1:{get_column_letter(len(HEAD))}{last}'

    build_summary(wb, col, L)
    build_decisions(wb, decisions)
    build_legend(wb)
    wb.move_sheet('Summary', offset=-wb.index(wb['Summary']))
    wb.active = 0
    wb.save(OUT)
    return len(rows)


def build_summary(wb, col, L):
    """Per-product counts by priority and maturity; live formulas over the Features sheet."""
    ws = wb.create_sheet('Summary')
    rng = lambda h: f'Features!${L(h)}$2:${L(h)}${N_ROWS}'
    P, PRI, MAT, RD, VER, TYP = (rng(h) for h in ('Product', 'Priority', 'Maturity', 'Readiness', 'Verified', 'Type'))
    head = ['Product', 'Features', 'Quality attributes', 'Must', 'Must at "5 Built" or later', 'Avg readiness (all)',
            'Avg readiness (Must)', 'Verified PASS', 'Proposed (not agreed)']
    for c, h in enumerate(head, 1):
        ws.cell(1, c, h)
    style_header(ws, 1, len(head), [CALC_HDR] * len(head))
    built = '+'.join(f'COUNTIFS({P},$A{{r}},{PRI},"Must",{MAT},"{m}*")' for m in '5678')
    for i, p in enumerate(PRODUCTS + ['All']):
        r = i + 2
        sel = f'{P},$A{r}' if p != 'All' else f'{P},"<>"'
        ws.cell(r, 1, p)
        ws.cell(r, 2, f'=COUNTIFS({sel},{TYP},"Feature")')
        ws.cell(r, 3, f'=COUNTIFS({sel},{TYP},"Quality attribute")')
        ws.cell(r, 4, f'=COUNTIFS({sel},{PRI},"Must")')
        b = built.format(r=r) if p != 'All' else '+'.join(f'COUNTIFS({PRI},"Must",{MAT},"{m}*")' for m in '5678')
        ws.cell(r, 5, f'={b}')
        ws.cell(r, 6, f'=IFERROR(AVERAGEIFS({RD},{sel}),"")')
        ws.cell(r, 7, f'=IFERROR(AVERAGEIFS({RD},{sel},{PRI},"Must"),"")')
        ws.cell(r, 8, f'=SUMPRODUCT(({P}=$A{r})*ISNUMBER(SEARCH("PASS",{VER})))' if p != 'All'
                else f'=SUMPRODUCT(({P}<>"")*ISNUMBER(SEARCH("PASS",{VER})))')
        ws.cell(r, 9, f'=COUNTIFS({sel},{MAT},"0*")')
        for c in (6, 7):
            ws.cell(r, c).number_format = '0%'
        body_style(ws, r, len(head), set(), set(range(2, len(head) + 1)))
    ws.cell(len(PRODUCTS) + 2, 1).font = Font(name=FONT, size=10, bold=True)
    readiness_rules(ws, f'F2:G{len(PRODUCTS) + 2}')

    # maturity x product matrix
    top = len(PRODUCTS) + 5
    ws.cell(top - 1, 1, 'Rows per maturity stage').font = Font(name=FONT, size=10, bold=True)
    hdr2 = ['Maturity'] + PRODUCTS + ['All']
    for c, h in enumerate(hdr2, 1):
        ws.cell(top, c, h)
    style_header(ws, top, len(hdr2), [CALC_HDR] * len(hdr2))
    for j, m in enumerate(MATURITY):
        r = top + 1 + j
        ws.cell(r, 1, m)
        for k, p in enumerate(PRODUCTS):
            ws.cell(r, 2 + k, f'=COUNTIFS({P},"{p}",{MAT},$A{r})')
        ws.cell(r, 2 + len(PRODUCTS), f'=COUNTIFS({MAT},$A{r})')
        body_style(ws, r, len(hdr2), set(), set(range(2, len(hdr2) + 1)))
    for c, w in zip(range(1, 10), (20, 11, 11, 9, 14, 12, 12, 10, 12)):
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.row_dimensions[1].height = 45
    note = top + len(MATURITY) + 2
    ws.cell(note, 1, 'All cells here are formulas over the Features sheet. Board-level production status lives in '
                     'pcb_status.xlsx.').font = Font(name=FONT, size=9, italic=True)


def build_decisions(wb, decisions):
    ws = wb.create_sheet('Decisions')
    for c, h in enumerate(DHEAD, 1):
        ws.cell(1, c, h)
    style_header(ws, 1, len(DHEAD), [MAN_HDR] * len(DHEAD))
    for i, d in enumerate(decisions):
        r = i + 2
        for c, h in enumerate(DHEAD, 1):
            ws.cell(r, c, d.get(h))
        body_style(ws, r, len(DHEAD), {2, 3, 4, 5, 7, 8}, {6})
    dropdown(ws, ['Open', 'Decided', 'Superseded'], f'F2:F{N_ROWS}')
    ws.conditional_formatting.add(f'F2:F{N_ROWS}', FormulaRule(formula=['F2="Open"'], fill=PatternFill('solid', fgColor=FILL['WARN'])))
    ws.conditional_formatting.add(f'F2:F{N_ROWS}', FormulaRule(formula=['F2="Decided"'], fill=PatternFill('solid', fgColor=FILL['PASS'])))
    for c, w in zip(range(1, len(DHEAD) + 1), (7, 30, 55, 60, 22, 10, 16, 30)):
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.freeze_panes = 'C2'


def build_legend(wb):
    ws = wb.create_sheet('Legend')
    lines = [('How to use', ''),
             ('Regenerate', 'python3 shared/pcb/hwlib/feature_sheet.py   (from Hardware/). Close the file first. '
                            'Your rows and edits are kept by ID; only new seed IDs are added.'),
             ('Yellow headers', 'Yours: edit freely, pick from the dropdowns. Add rows with a new ID (SH-nn, BC-nn, US-nn).'),
             ('Green headers', 'Formulas: Readiness (from Maturity) and the whole Summary sheet.'),
             ('Feature vs Quality attribute', 'Feature = something the product does (functional requirement). Quality '
              'attribute = how well / under what conditions it does everything (non-functional: testability, latency, '
              'ruggedness). Grey-shaded Type cells mark quality attributes.'),
             ('Priority (MoSCoW)', 'Must = no show without it. Should = expected, workaround exists. Could = nice to '
              'have. Won\'t (now) = explicitly out of scope for now.'),
             ('Target', 'When it has to work: This order (in the boards being ordered now), Bring-up (on the Rev A '
              'bench), First show, Rev B (wearable unit), Later.'),
             ('Implementation', 'Primary way the feature is realised. Tier = modularity tier from roadmap.md '
              '(A isolate, B COTS bypass, C daughterboard, - not a circuit).'),
             ('Verify by (IADT)', 'Test = measured against a number. Demonstration = shown to work, pass/fail. '
              'Inspection = look at the design or part. Analysis = calculation or simulation.'),
             ('Verified', 'Same stoplight words as pcb_status: has the acceptance criterion been met?'),
             ('Readiness', 'From the Maturity digit: ' + ', '.join(f'{m[0]} = {p:.0%}' for m, p in zip(MATURITY, MAT_PCT))
              + '. Deferred and dropped rows are excluded.'),
             ('Decisions', 'Open choices that block rows; the Depends on column points to them (D-nn).'),
             ('', ''),
             ('Maturity stages', '')] + [(m, d) for m, d in MAT_DEF.items()]
    for r, (k, v) in enumerate(lines, 1):
        a, b = ws.cell(r, 1, k), ws.cell(r, 2, v)
        a.font = Font(name=FONT, size=10, bold=(v == '' and k != ''))
        b.font = Font(name=FONT, size=10)
        b.alignment = Alignment(wrap_text=True, vertical='top')
    ws.column_dimensions['A'].width = 26
    ws.column_dimensions['B'].width = 110


def main():
    prev_rows = prev_dec = None
    if os.path.exists(OUT):
        wb = load_workbook(OUT)
        prev_rows, prev_dec = read_sheet(wb, 'Features'), read_sheet(wb, 'Decisions')
    dseed = [dict(zip(DHEAD, d)) for d in DSEED]
    n = build(merge(prev_rows, SEED), merge(prev_dec, dseed))
    print(f'wrote {OUT}: {n} rows')


if __name__ == '__main__':
    main()

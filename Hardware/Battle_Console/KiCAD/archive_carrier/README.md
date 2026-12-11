# Archived: console carrier (rev 0.5)

Terminated 2026-12-10, never ordered. The user replaced the carrier with off-the-shelf parts (USB hub, 12->5 V buck,
power distribution). Reasons:

- Fab + assembly cost. It was a 4-layer 165 x 63 mm board with 96 placements and 16 extended parts.
- Risk. Several blocks (2x USB2514B multi-TT hub, the TPS565208 buck, 90-ohm USB routing) had never been tested.
- The off-the-shelf parts are cheap, easy to buy and low enough for the chassis.

State at archive: rev 0.5 fully routed, DRC clean, JLC DFM passed (commit 19c348e). The JLC `production/` output, the
DFM report and `carrier_mount.json` are kept here unchanged. `archive_rev0/` is still the reference for
`hwlib/test_blocks.py` (ESP32-S3 + host USB blocks).

Reusable for other boards: the USB ESD/PTC port block, the USB2514B straps (unverified), the TPS565208 buck (loop
layout never fixed: see REMAINING.md #4) and the mid-mount USB-A footprint work.

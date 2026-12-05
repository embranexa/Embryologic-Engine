# Modular lapdock v1 spec

Nov 29, 2026 · @asd

A backpack-portable, C-folding dual-screen lapdock for a FormD T1 (B650I AORUS Ultra, RTX 4080), used 2–5 m from the PC for real-time AV performance. One sleeved umbilical, one push at the lapdock, and everything tall is a detachable dock module.

## Key decisions

| Area | v1 decision | Why |
| --- | --- | --- |
| Form factor | Three slabs in a C-fold: base (C), lower screen (A), upper screen (B) | Closes to one slab \~375×235×45 mm that fits a backpack |
| Displays | Two 16" 2560×1600 matte IPS panels, 60–100 Hz, no flicker | Show output goes to the projector; the lapdock is for control |
| Touch | The lower screen (A) has touch and tilts to \~15–25° | Touch profiles sit next to the physical controls |
| Video link | Two DP 1.4 fiber (AOC) cables, one per screen | 5 m is too far for passive DP; no MST, so touch-to-display mapping can't swap |
| USB link | Passive USB 2.0, 5 m, into an internal USB 2 MTT hub | Within spec, and no USB 3 noise near the 2.4 GHz receiver |
| Power | 12 V from the T1's PSU (fused) through the umbilical, plus a USB-C PD input | Rear USB-C gives only 10 W; the PD input lets a power bank take over |
| Keyboard | Low-profile Choc split keyboard, two docked halves, QMK | Ergonomic, and works detached |
| Pointing | Built-in Azoteq TPS65 trackpad plus a detached Ploopy trackball | A ball doesn't fit under the lid; the pad is \~3 mm thick |
| Controls | Detachable cartridge-grid module (encoders, faders, buttons) | Full-size knobs; comes out for packing |
| VR receiver | ESP32-S3 USB stick in a side port, used only for ESP-NOW | Stays dedicated to the suit, sits in open air near the performer |
| Modularity rule | Every pocket has the same 6-pin magnetic pogo dock | Modules shorter than the pocket stay in when closed; taller ones come out |

## Architecture

&#91;embedded content: system architecture · PC, umbilical, base, spine, modules\]

Video goes straight from the port bay through the hinge to the spine's driver boards; everything else is a USB 2 device on the base's hub, so any module can move between pockets and side ports.

## Form factor and folding

The base, the lower screen and the upper screen fold in a C-fold and close to about 375×235×45 mm.

**Folding order**

1. A folds face down onto the base, like a laptop lid. Rubber bumpers on the base rim keep the glass off the keys.
2. B flips 180° over A's back and lands face down on it. B's back becomes the outer shell.
3. Tall modules (grid, detached trackball) come out first and go in a backpack pocket.

**Hinges**

- **C–A hinge:** friction hinges along the base's rear edge. They carry one thin flexible DP cable per screen, the touch USB and power. Fiber cables never pass through a hinge.
- **A–B hinge (the spine):** a barrel about 15–20 mm across. Its diameter gives the offset B needs to fold back over A. It holds both screen driver boards.

**Modes**

| Mode | A (lower, touch) | B (upper) | Use |
| --- | --- | --- | --- |
| Desk / performance | Leans back \~15–25° on a fold-out foot | Upright | Touch profiles + grid + keys; table depth \~45–50 cm |
| Viewing | Upright on a kickstand | Stacked above A | Watching the TD network, no touch |
| Closed | Face down on the base | Face down on A's back | Transport |

**Balance:** B sits high and pulls the unit backward. Use a fold-out foot or kickstand on A's back instead of very stiff hinges, and keep the base heavy at the front (power stage, steel plate). Holding A+B on hinges alone would take about 1.5 N·m per hinge.

**Thickness budget**

| Layer | Thickness |
| --- | --- |
| Base (pocket depth \~15–16 mm + floor + rim) | \~22 mm |
| Screen A (panel + touch glass + backplate) | \~8 mm |
| Screen B (panel + backplate) | \~7 mm |
| Bumpers and gaps | \~5 mm |
| Closed total | \~42–45 mm |

## Connection

One 5 m sleeved umbilical, detachable at both ends: 3 plugs at the PC, 1 push at the lapdock.

| Line | Cable | PC end | Lapdock end | Notes |
| --- | --- | --- | --- | --- |
| Video A | DP 1.4 fiber AOC, 5 m | GPU DP1 | Port bay | Direction-marked (source/display); coil loosely, no kinks |
| Video B | DP 1.4 fiber AOC, 5 m | GPU DP2 | Port bay | Leaves DP3 + HDMI free for show outputs |
| USB | Passive USB 2.0, 5 m | Rear USB-A | Port bay | Feeds the internal hub |
| Power | 2-core 16 AWG, 12 V | Fused PSU lead | XT30 in the port bay | \~0.4 V drop at 35 W |

**Harness:** expandable braided sleeve (about 13–19 mm), heat shrink and a strain-relief clamp at each end. About 15 cm from each end the cables split into separate tails.

**Lapdock-end gang plug:** a 3D-printed shroud holds DP, DP, USB and XT30 so one push seats all four into a recessed port bay on the base's left side. Mount each plug in the shroud with about ±0.5 mm float so tolerances don't jam it. Two screws or a latch hold it in place.

**PC-end power exit:** a SATA power connector (about 54 W available at 12 V) or a spare PCIe 6-pin runs to a 5 A inline fuse and leaves the T1 through a printed grommet.

**Setup:** plug DP, DP and USB into the PC, plug in the power lead, then push the gang plug into the lapdock. The PSU feed means no separate brick or extra wall outlet.

## Power

Peak draw is about 35 W. The 12 V PSU feed covers it with headroom, and a \~90 Wh power bank runs it for about 2–2.5 hours.

| Load | Watts (approx.) |
| --- | --- |
| Two 16" panels + driver boards | 16–24 |
| Speakers + amp | 2–5 |
| Webcam + ring light | 3–5 |
| Hub, keyboard halves, trackpad, touch, ESP32, grid | \~3 |
| Peak total | \~35 |

**Power path**

1. Two inputs: 12 V from the umbilical (XT30) and a USB-C PD sink port on the base (asks for 15–20 V).
2. An ideal-diode controller joins them, so either input works and a power bank can take over if the umbilical is pulled.
3. A buck-boost converter (9–24 V in) makes a steady 12 V rail for the driver boards. A plain buck can't do this because the input may already be 12 V.
4. A 5 V 5 A buck feeds the USB hub, dock ports and ring light.
5. Fuses on each rail; a power LED on the base.

Motherboard USB is ruled out: the rear USB-C gives only 10 W.

## Displays and touch

Two identical 16" 16:10 panels. Only the lower one (A) gets touch.

| Spec | Target | Why |
| --- | --- | --- |
| Size / resolution | 16", 2560×1600 | Sharp enough for TD networks without heavy scaling |
| Refresh | 60–100 Hz (120 Hz if the driver board supports it) | Show output is rendered for the projector, not these screens |
| Panel type | IPS, not OLED | TD's static interface would burn into OLED |
| Surface | Matte / anti-glare | Stage lighting and projector spill |
| Dimming | No flicker (DC dimming), low minimum brightness | A bright screen blinds you and lights your face in a dark venue |
| Input | DP-input eDP driver board, matched to the exact panel part number | Most sellers match boards to panels; check the refresh limit |
| Touch (A only) | Projected-capacitive glass + USB controller, with water rejection | USB touch goes straight to the hub; no driver work |

**Getting touch, v1:** take apart a 16" portable touch monitor. You get the panel, touch glass, USB touch controller and driver board as a set that already works.

**Alternative:** a raw panel plus a separate 16" PCAP touch kit (glass + USB controller).

**Avoid:** touch panels pulled from 2-in-1 laptops. Their controllers use the laptop's internal I2C bus, not USB.

**Windows setup:** map touch to screen A once with "Calibrate the screen for pen or touch input" (Setup). Two separate DP cables keep the display order stable, so the mapping holds.

## Base layout and dock spec

The base is a \~375×235×22 mm tray: a raised rim, three dock pockets, a built-in trackpad and all the electronics underneath.

```
                 rear edge — hinge to screen A
┌───────────────────────────────────────────────────────────┐
│ [ rear bay ~350×85: grid module(s) ...................... ] │
│                                                           │
│ [ left half ]      [ trackpad 65×49 ]      [ right half ] │
│     thumbs ↘                              ↙ thumbs        │
└───────────────────────────────────────────────────────────┘
 left side: umbilical port bay · USB-C ×2 · USB-A ×2 · 3.5 mm
 right side: USB-C PD power input
```

**Pockets**

| Pocket | Size (approx.) | Holds | Stays in when closed? |
| --- | --- | --- | --- |
| Left half | \~150×110 mm | Left keyboard half | Yes (\~15 mm tall) |
| Right half | \~150×110 mm | Right keyboard half | Yes |
| Rear bay | \~350×85 mm | One or more grid modules | Only low-profile modules |

The rule: **pocket depth \~15–16 mm.** A module shorter than that can stay docked when the lid closes; a taller one comes out for packing.

**Dock connector:** a 6-pin magnetic pogo pair (off the shelf), plus four 6×2 mm magnets and two alignment pins per pocket.

| Pin | Signal | Notes |
| --- | --- | --- |
| 1 | 5 V | Up to 1 A per port, polyfuse |
| 2 | GND |  |
| 3 | USB D+ | From one hub port |
| 4 | USB D− |  |
| 5 | Split link | Serial line between the two keyboard pockets; unused elsewhere |
| 6 | ID | Resistor to GND in the module tells the base what is docked |

**Side ports:** two USB-A and two USB-C (USB 2, from the hub) for the ESP32 stick, trackball, drives and MIDI gear, plus 3.5 mm headphone out.

**Internal electronics (under the deck):** two cascaded USB 2 MTT hubs (GL852G or FE2.1 based, \~11 ports used: 3 pockets, 4 side ports, trackpad, touch, audio, webcam dock), USB audio codec + 2×3 W amp + speakers firing up through the rim, power stage, trackpad controller.

## Modules

Every module is a USB 2 device. The base only provides power, USB and a pocket.

### Split keyboard (docked, two halves)

- **Board:** low-profile Choc split. Sofle Choc or Lily58 Choc (58 keys, number row) if both halves fit the pockets; Corne Choc (42 keys) if not.
- **Controller:** RP2040 per half, running QMK.
- **Docked:** the base links the halves through pin 5 of both pockets. Whichever half is docked in the master pocket talks USB.
- **Detached:** a short USB-C or TRRS cable joins the halves, and one USB-C cable goes to a base side port.
- **QMK extras:** thumb keys send left/right click; a layer for numbers and F-keys; tap-vs-hold keys.

### Trackpad (built in)

- **Part:** Azoteq TPS65 (65×49 mm, multi-touch, I2C), between the thumb clusters.
- **Controller:** its own RP2040 running QMK's Azoteq driver: tap to click, two-finger scroll.
- **Limit:** Windows sees a mouse, not a precision touchpad, so 3–4 finger gestures don't work.

### Control grid (detachable)

- **Frame:** a fixed carrier PCB with a pocket grid at 25 mm pitch (4×3 to start, about 110×85 mm). The layout changes by swapping cartridges, not by changing the frame.
- **Cartridges:** a tiny PCB with one control and an ID resistor. Types: encoder with push, button, pot, 45 mm fader (spans 3 cells), and low-profile versions (SoftPot strip, flat knob).
- **Socket:** v1 is a 2×4 2.54 mm header with the top plate screwed down. v2 is spring pogo pins on the carrier, gold pads and magnets on the cartridge.
- **Controller:** RP2350B (48 GPIO). Encoders on direct GPIO decoded by PIO; faders, pots and ID pins through two 74HC4067 analog muxes.
- **Firmware:** class-compliant USB MIDI. Reads cartridge IDs at boot and every \~200 ms, numbers CCs by cell, sends the layout as SysEx so a TouchDesigner component can auto-map it. Encoders send relative CC so profile switches never jump.
- **LEDs:** SK6812 rings on the carrier around each cell, under a translucent plate.
- **Use:** docked in the rear bay, or anywhere on a USB-C cable.

### ESP32 VR receiver (side port)

- **Part:** ESP32-S3 USB stick: LilyGO T-Dongle-S3, Waveshare ESP32-S3-GEEK or M5Stack AtomS3U.
- **Job:** ESP-NOW receiver for the suit (2 nodes at 15–30 Hz, about 15 kB/s). Nothing else.
- **Placement:** in the side USB-A port farthest from any 2.4 GHz dongle, sticking out into open air.
- **Link reliability:** pick the channel at soundcheck, send each packet twice with a sequence number, try ESP-NOW long-range mode if needed. Upgrade to a U.FL board on an extension if range suffers.
- **PC side:** TouchDesigner's Serial DAT reads it directly, or a small bridge converts it to OSC.

### Webcam and ring light (detachable)

- **Camera:** Arducam-style UVC board in a printed puck with a 6-pin magnetic pogo connector. Test MediaPipe on mono global-shutter sensors before choosing one; a fast RGB sensor is the safe default.
- **Dock points:** top edge of screen B (calls, face), and a front-facing dock on the base edge or a short gooseneck aimed at the hands (gesture tracking).
- **Ring light:** white LEDs behind a diffuser, constant-current or >20 kHz PWM. No WS2812 (flickers on camera).

### Trackball (detached)

- **Part:** Ploopy (open source, QMK, wired USB-C) into a base side port. Wired avoids another 2.4 GHz device near the ESP32.

## Parts list

The v1 build comes to roughly $1,200–1,800, not counting machined aluminium shells. Prices are approximate estimates, not checked against current listings.

| Group | Part | Qty | Est. USD | Notes |
| --- | --- | --- | --- | --- |
| Displays | 16" 2560×1600 portable touch monitor (to take apart) | 1 | 200–300 | Screen A: panel, touch glass, touch controller, driver board |
| Displays | 16" 2560×1600 matte IPS eDP panel | 1 | 100–180 | Screen B; match it to A if possible |
| Displays | DP-input eDP driver board for that panel | 1 | 40–70 | Matched to the panel part number; check max refresh |
| Displays | Thin flexible DP cables, \~40 cm | 2 | 20 | Base to spine, through the C–A hinge |
| Mechanics | Friction hinges, \~0.5–1 N·m | 2 | 20–40 | C–A hinge |
| Mechanics | 360° / barrel hinge hardware | 2 | 20–40 | A–B spine |
| Connection | DP 1.4 fiber AOC, 5 m | 2 | 80–120 | Club3D, Cable Matters, or similar |
| Connection | USB 2.0 cable, 5 m | 1 | 10 | Passive |
| Connection | 16 AWG 2-core cable 5 m, XT30 pair, 5 A inline fuse, SATA power lead | 1 set | 20 | PSU feed |
| Connection | Expandable braided sleeve, heat shrink, strain-relief clamps | 1 set | 15 |  |
| Power | USB-C PD sink / trigger board (15–20 V) | 1 | 10 | Power bank input |
| Power | Ideal-diode OR board | 1 | 10–15 | Joins PSU and PD inputs |
| Power | Buck-boost converter, 9–24 V in, 12 V 5 A out | 1 | 15–25 | Driver board rail |
| Power | Buck converter, 5 V 5 A | 1 | 10 | Hub, dock ports, ring light |
| Base | USB 2 MTT hub boards (GL852G / FE2.1) | 2 | 20 | Cascaded |
| Base | USB audio codec, 2×3 W amp, small speakers | 1 set | 25 |  |
| Base | 6-pin magnetic pogo connector pairs | 8 | 30 | 3 pockets, 2 webcam docks, grid, spares |
| Base | 6×2 mm neodymium magnets, alignment pins | 1 set | 10 |  |
| Base | PETG / CF-nylon filament, steel weight plate, heat-set inserts, screws, bumpers | 1 set | 60 |  |
| Keyboard | Sofle Choc or Lily58 Choc PCBs + case parts | 1 set | 40–80 | Corne Choc if pockets are tight |
| Keyboard | RP2040 controller boards (Pro Micro footprint) | 2 | 10–20 |  |
| Keyboard | Choc v1 switches + low-profile keycaps | \~60 | 50–90 |  |
| Keyboard | TRRS or USB-C link cable, short | 1 | 10 | For detached use |
| Trackpad | Azoteq TPS65 module | 1 | 30–50 |  |
| Trackpad | RP2040 board | 1 | 5 |  |
| Grid | Carrier PCB + cartridge PCBs (JLCPCB/PCBWay) | 1 run | 40 |  |
| Grid | RP2350B board | 1 | 10–15 |  |
| Grid | EC11 encoders with push | 12 | 20 |  |
| Grid | 45 mm slide pots | 4 | 20 |  |
| Grid | Knobs, fader caps, 74HC4067 muxes, SK6812 LEDs, 2.54 mm headers | 1 set | 35 |  |
| VR receiver | ESP32-S3 USB stick | 1 | 15–25 | T-Dongle-S3, ESP32-S3-GEEK or AtomS3U |
| Webcam | Arducam-style UVC camera board | 1 | 40–80 | Check MediaPipe performance first |
| Webcam | White LED ring, constant-current driver, diffuser | 1 set | 10 |  |
| Pointing | Ploopy trackball (wired) | 1 | 100–150 | Or a kit |
| Optional | CNC aluminium base and screen backplates | 1 set | 150–400 | v2 shells |

## Build phases

Each phase ends with a test that has to pass before the next phase starts.

1. **Bench test the signal chain.** PC → two 5 m fiber DP cables → both panels on the bench; USB 2 5 m → hub → touch, ESP32 stick, webcam. Gate: both screens stable after sleep/wake, touch maps to A, ESP-NOW packet loss measured with the hub running.
2. **Power stage.** PSU feed, PD input, ideal-diode join, 12 V and 5 V rails on the bench. Gate: unplugging either input causes no screen flicker; rails stay within ±5% at full load.
3. **Modules on their own.** Build the split keyboard, trackpad and a 4×3 grid with header cartridges; each runs on a USB cable. Gate: all show up as standard USB devices; grid layout SysEx reaches TouchDesigner.
4. **Base v1 (3D printed).** Pockets, rim, port bay, pogo docks, gang plug. Gate: docking/undocking modules works by feel; gang plug seats in one push.
5. **Screens and hinges.** Screen backplates, spine barrel, C–A hinges, kickstand / foot. Gate: folds closed at ≤45 mm; desk mode doesn't wobble under touch; doesn't tip backward.
6. **Show rehearsal.** Full setup from the backpack, a TouchDesigner set with the suit live. Gate: setup in under 5 minutes, one hour with no dropouts.
7. **v2 refinements.** Pogo cartridges, machined shells, low-profile grid cartridges, U.FL receiver if range needs it.

## Open questions

- [ ] Which keyboard: Sofle/Lily58 Choc (58 keys) fits two \~150 mm pockets plus the trackpad in 375 mm? Measure, or fall back to Corne Choc.
- [ ] Grid footprint: confirm 4×3 at 25 mm pitch, or draft the layout first.
- [ ] Which exact panels: find a 16" touch monitor whose panel has a matching non-touch twin and a DP driver board for B.
- [ ] Does the 4080's DP spacing and the T1's rear clearance allow fiber cable heads side by side?
- [ ] Where does the PSU power lead leave the T1 (grommet location)?
- [ ] Webcam sensor: RGB rolling shutter vs mono global shutter, tested with MediaPipe hands.
- [ ] Hinge torque: recalculate with the weighed screen modules.

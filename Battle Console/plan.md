[accelerations/optimizations]
- consolidate loose peripherals into assembly { ergonomic keyboard, monitor, ESP32 dongle, magnetic detachable webcam, USB hub, cable management }
- consolidate cables into harness { power, video, USB-C }

[expansions]
- touch screen in control base
  - 45 degree acrylic beamsplitter (pepper's ghost) -> hologram illusion
- C-fold dual monitor
- dock for MIDI controller


[level_1]
- monitor
  - 15.6" bare panel LCD
  - eDP driver board
- keyboard
  - QMK
- chassis
  - plates
    - draft: [polycarbonate] sheet + custom cutting via scoring knife
    - final: [alumninum] laser-cut flat stock for slabs { SendCutSend, Ponok }
  - functional connectors
    - [PETG] build123d + Elegoo CC
    - modular generator scripts

[shopping_cart]
- monitor: LP156WF6-SPK6 LP156WF6(SP)(K6) LCD Screen 15.6" (30-pin eDP, 1920x1080)
  - no mounting tabs -> VHB tape to backplate / printed frame
- eDP: H/D Controller Driver Board for 11.6'' 13.3'' 14'' 15.6'' 1920x1080 30 Pin eDP (not for 1366x768) LCD Screen
  - confirm: DC 12V barrel jack input (not USB-C-only power); video input usable from GPU (HDMI/DP)
  - ask seller to match firmware to LP156WF6-SPK6; check included eDP cable length
- video cable: PC GPU -> driver board (HDMI or DP, per board input), 5m
- keyboard (temporary, level 1): Ultra-Slim Wired Keyboard, 78 Scissor Keys, USB & Type-C (prebuilt, no numpad)
  - remap via PowerToys / AutoHotkey; not QMK
  - later/side project: bare laptop keyboard + RP2040 + FFC breakout -> QMK (prefer 13-14" layout, no numpad)
- power (PC PSU -> no AC):
  - SATA (or Molex) -> 12V lead, from FormD T1 PSU
  - inline blade fuse holder + 5A fuse
  - 16 AWG 2-core wire, 5m (runs in harness)
  - XT30 connectors (lapdock end)
  - 12V -> 5V 3A buck converter (powers USB hub)
- cable harness: Alex Tech 25ft - 1/2 inch Cord Protector Wire Loom Tubing Cable Sleeve Split Sleeving - Black
  - fine for level 1; later: expandable braided sleeve 13-19mm (coils better, fits DP+DP+USB+16AWG)
- USB MTT hub: 1Pc USB 2.0 7-Port Hub Module, Type-C and PH2.0 Horizontal Mount Board
  - USB 2 per spec (avoids USB 3 2.4 GHz noise near ESP32); self-powered from 5V buck
  - check hub chip if MTT matters (not critical for keyboard + ESP32)
  - dropped: Yottamaster 7 Port USB 3.0 HUB (USB 3)
- filament (connector material): PETG
- plate material: polycarbonate, from Home Depot
  - scoring only works on thin sheet (~1.5mm or less); thicker -> fine-tooth saw / jigsaw
  - don't confuse with acrylic (Optix): scores easily but brittle
- ESP32 USB dongle (ESP-NOW receiver + link diagnostics: RSSI, pkt/s, loss %, last seen):
  - side-port stick: Waveshare ESP32-S3 Geek (1.14" 240x135 LCD, USB-A, case included)
  - built-in alternative: Waveshare ESP32-S3 1.47inch Display Development Board (172x320, USB-C, RGB LED)
    - mount in base, screen through top plate; keep antenna behind plastic / at edge (aluminum shields it)
  - alternative: LILYGO T-Dongle-S3 (0.96" 80x160 LCD, USB-A, APA102 LED; screen small)

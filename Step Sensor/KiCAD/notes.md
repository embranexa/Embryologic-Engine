[general]
- J - jack, connector
- U - module

- net labels > wiring
    - side bar > highlight nets
- symbol - electrical / footprint - physical

[ss_v2_schematic]
jacks:
- J1 - FPC 20pin 1mm ZIF
- J2 - USB-C
- J3 - lipo, JST 2mm

modules:
- U1 - 16p MUX
- U2 - ESP32-C3
- U3 - charger
- U4 - LDO voltage regulator (lipo[3.7V-4.2V] -> ESP[3.3V])

USB-C 5V ─┬─► U3 charger ──► LiPo (J3)
          │                    │
          ├─► D1 ──┐   ┌── Q1 ◄┘   (Q1 on only when USB is unplugged)
          │        ▼   ▼
          │        VSYS ──► SW1 enables ──► U4 LDO ──► 3.3V ─► ESP, mux
          │
          └─ R2/R3: tell the charger it may draw 5V

2,5,8,11,6,9,SENSE,12,3,NA,0,1,4,7,GND,15,14,13,10,NA

0,1,2,3,5,6,SENSE,7,4,NA,12,13,8,9,SENSE,15,14,11,10,NA

[KiCAD_phases]
- schematic, symbols
- ERC : electrical rules check
- netlist
- measurements, footprints
- floorplan
- board model
- DRC : design rules check
- routing
- export

[PBCWay_phases]
- order
- receipt/acquisition

[tracing/routing]
- vias cant be directly on top of most (soldered?) pins
- power lines should be thick and mostly on front
- vias (V) > microvias (ctrl+V)
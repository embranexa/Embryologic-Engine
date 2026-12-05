problem: PCB turnkey fab is:
- expensive ($130)
- long delivery time (1 month)
- monolithic (offers virtually no customizability)

Problem Statement: PCB Turnkey Assembly is expensive ($130) and slow (1 month). Current prototype is unproven, monolithic and unserviceable, so errors/defects force a full-board scrap, amplifying iteration costs.

solutions:
- minimize delivery time
- minimize rework by validating PCB design
- minimize cost of rework by making PCB modular
- maximize customizability by making PCB modifiable

[turnaround]
- lead time optimization/truncation
- use suppliers local to fab (XX TE Connectivity: ZIF Connector XX)
- validate part availability
- unique part consolidation; reduce SMT feeders ?
- get quotes from multiple fabs { PCBWay, JLCPCB (both based in Shenzhen!) }
- lean more on DIY techniques; DNP

[validation/prevention]: ensure circuit works before ordering; prevent rework
- design validation / pre-flight checks
- SPICE
- datasheet audit
- ERC/DRC

[modularity/isolation]: minimize costs of rework; isolate rework
- DFS: Design for Serviceability
- optimize MTTR : Mean Time to Repair
- sub-PCB architecture
- carrier, daughterboard, mezzanine
    - https://jlcpcb.com/blog/daughter-boards-flexibility
    - expansion cards -> scalability
- mouse bites, V-score panelization
    - designing multiple sub-circuits on a single board separated by mouse bites (perforated break-off tabs)
    - Overseas fabs (like PCBWay or JLCPCB) charge extra if they detect distinct circuits on one panel
    - https://www.pcbway.com/pcb_prototype/PCB_V_Scoring.html
    - KiKit
- overlapping footprints for swappable components
- standardized interconnects

[diagnostics/location]: locate bugs
- 0-Ohm Power Rail Isolation
- test points / hooks
- diagnostic LED indicators
- silkscreen markings

[modifiability]: capacity to fix bugs
- post-delivery customizability / escape hatches
- solder / isolation jumpers

[plugins]
- board 2 pdf
- interactive html bom
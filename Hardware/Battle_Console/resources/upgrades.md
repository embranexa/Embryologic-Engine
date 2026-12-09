[context]

building DIY lapdock chassis. basically just a laptop only consisting of peripherals

- upper compartment { LCD
- lower compartment { eDP, low profile keyboard, PCB (USB MTT hub + power management)
- clamshell folding (constant torque friction hinges)
- briefcase bracket handle

each compartment has 5 panels: 4 sides + 1 major (suggest better terms)

- baseplate (lower) + backplate (upper) = 2.3mm polycarbonate, 36cm x 24cm
- side panels = 3d printed PETG; not strong enough to support heavy stuff
- panel connectors have all been prototyped, with one weak link (#1)

[challenges]

1. front/rear panel sub-panel connector: 36cm > 25.6cm bed size of printer, so these long panels need to be printed as 2 pieces. furthermore, an additional connector is required for them
2. mounting hinges on rear
  - does hinge hold closed? or do i need additional piece for that
3. mounting bracket handle on side
4. mounting LCD in upper compartment
5. mounting keyboard, eDP and PCB in lower compartment

[general]

primary structural rule: route all mechanical loads (hinge torque, handle weight, and flexing) directly into the 2.3mm polycarbonate panels, treating the printed PETG side panels strictly as spacers and enclosures

https://www.instructables.com/Briefcase-Computer-With-Raspberry-Pi/

stainless steel rods

- anisotropy: physical properties { tensile strength, interlayer adhesion } depend on print orientation

[front/rear_split_panel_connector]

- screw both into chassis (vertical)
- screw joint at juncture (horizontal)
- interlocking joint - prevent twisting
- accomodate l-brackets for handle + latch
- built-in platform for keyboard

- cosmetic/ergonomic thing:
    - Splice Joint Alignment: Chamfer the mating edges of your 18cm split joints by 0.5mm at 45°. This hides minor 3D printing tolerances and prevents an unsightly uneven seam.
    - By adding a 0.5mm to 1.0mm chamfer (bevel) to the outer mating edges of both halves, you create a deliberate, intentional "V-groove" where they meet.

[hinges+handle]

- L-brackets bolted to baseplate/backplate
- merge handle with latch hasp
- PETG vs aluminum/steel

[LCD_mount]

- embedded mounting holes; screws + nuts; M2?
- side panels involved? or just backplate
- foam cushion: 1mm EVA foam tape
- slightly recessed behind upper perimeter rail to create space for slightly raised keyboard

[keyboard_mount]

- platform on front panel
- Print internal cross-ribs (support struts)
- flush or slightly proud above the lower perimeter rail

[eDP/PCB_mount]

- mounting standoffs/pads
- Keep 3.5mm–4.5mm clearance under the eDP board to prevent back-side SMD solder spikes or heat sinks from contacting the polycarbonate

[latch]

- mechanical latch vs neodymium disc magnets
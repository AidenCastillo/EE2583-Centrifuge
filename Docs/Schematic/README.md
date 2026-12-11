# Centrifuge schematic (KiCad 7+)

Open `centrifuge.kicad_pro`. It's one A3 sheet with the PIC16F1829 in the middle.

- **Wires** connect parts that sit near their PIC pins: the LEDs, the run switch, the safety magnet, fan PWM and the tach filter cap, MOSFET → fan, and mux → displays.
- **Net labels** carry the longer runs: the encoders, Bluetooth/UART, I2C from the PIC to the mux, fan tach, and fan power enable.
- **Pin map** comes from `Firmware/` on `master` (e891201) and matches `Docs/KICAD_PINOUT.md` (if present).
- **Project symbols** live in `Centrifuge.kicad_sym` (USB-C PD trigger, MOSFET switch, two-pole run switch). `sym-lib-table` registers that library.

Footprints aren't assigned yet. Run ERC in KiCad before sharing.

**AI attribution:** this schematic was generated with help from Claude (AI) from the firmware pin map, then reviewed by the team.

`Centrifuge Micro 1 Schematic.pdf` is a quick preview render. Re-export from KiCad (File → Plot → PDF) for an exact copy.

# EE2583 centrifuge project overview

**Branch:** `feature/time-encoder`

**Updated:** November 13, 2026

The project uses a PIC16F1829 to control centrifuge speed and run duration.
Settings can be entered with the local controls or through the Python desktop
controller. The PIC measures motor speed, adjusts drive toward the selected RPM,
and reports operating values on an OLED and over the serial connection.

This summary describes the current software and the hardware results reported
during this session. It is not a claim that every operating condition or the
complete mechanical assembly has been validated.

## How a run works

The operator selects speed and time, then confirms and starts the run. The motor
spins up while the full selected duration remains available. When measured speed
first reaches within 50 RPM of the target, the timed portion begins. At zero
remaining seconds, the existing completion logic ends the run.

The same countdown supplies the OLED, serial status and run completion. It uses
the existing timer rather than a second clock for the screen. Once counting has
started, later speed dips do not pause it. A repeated START reloads the duration
and waits for speed again. There is currently no automatic spin-up timeout.

## Local controls

The speed encoder selects 0–4500 RPM in 100-RPM steps. Its button retains the
existing confirmation/start behavior. A speed preview and its timeout determine
whether a press confirms a new speed or starts a stopped run.

The timing encoder selects 30–120 seconds in five-second steps. The selection
wraps at both limits. It changes immediately while stopped and ignores movement
during a run. The timing encoder's switch is not used. Both encoders share one
decoding routine, but each maintains its own movement state.

## Motor feedback and drive

The PIC counts tachometer pulses, calculates and filters RPM, and adjusts PWM
drive using the difference between selected and measured speed. The current
control routine treats low-speed operation differently from higher speeds.
PWM polarity is configurable for the existing transistor/direct-drive wiring.

The active-low brake input remains on RB7. The motor-control routine forces
drive off when that input is active. This is the existing behavior; this update
did not introduce a new latched brake/fault state or a programmed ramp profile.

## Display

Compact mode shows:

| Label | Meaning |
| --- | --- |
| `TIME` | Selected duration while stopped |
| `LEFT` | Remaining duration while running, held steady during spin-up |
| `SET` | Selected/committed target speed |
| `SET*` | Speed preview awaiting confirmation |
| `NOW` | Measured RPM |

Text is centered with margins, and old characters are overwritten when a number
gets shorter. The detailed display remains available by setting
`OLED_COMPACT_UI` to `0` in `include/config.h`. Timing-knob direction can be
changed independently with `TIME_ENCODER_DIRECTION` in that same file.

## Computer control and presets

The desktop controller in `python/centrifuge_controller.py` provides live plots,
a target slider, START/STOP and two preset controls. It uses the existing
9600-baud serial link. `Firmware/run_controller.py` selects a Linux serial port
without editing the original controller or changing the wiring.

The desktop START button sends the slider target before START, so it can replace
a speed chosen at the physical knob. Preset 1 currently loads settings only;
Preset 2 loads and starts. These existing application behaviors are documented
in the session guide. The GUI does not separately label the spin-up phase.

Preset storage has five RAM slots, with two exposed by the current serial and
desktop controls. Presets do not survive power loss. Preset durations can exceed
the local timing knob's range. Although the preset structure contains ramp-time
fields, the current run path does not apply timed ramps from those fields.

The repository also includes a motor-control simulator and an Android/Bluetooth
prototype. They are separate from the current tested local-control path; the
Android prototype still contains a placeholder device name and uses a different
start-command form.

## Current connections

| Function | PIC signal |
| --- | --- |
| Speed encoder A / B / switch | RA4 / RB5 / RC0 |
| Timing encoder A / B | RA0 / RA2 |
| Timing encoder switch | Unconnected |
| Brake input | RB7 |
| Tachometer | RA5 |
| Motor PWM | RC3 |
| OLED SDA / SCL | RB4 / RB6 |
| UART TX / RX | RC4 / RC5 |
| LED moved from RA2 | RC2 |

The former RA0 brake-output assignment was removed. The brake input remains in
place. See the wiring guide for encoder power/common connections and resistor
details. These names identify PIC signals rather than physical package pins.

## Build and test status

The firmware builds with XC8 3.10 for the PIC16F1829. The latest build uses
7,319 of 8,192 program words (89.3%) and 382 of 1,024 RAM bytes (37.3%). Existing
compiler warnings remain. Generated outputs are not part of this source commit.

Host tests pass for encoder movement and wrapping, comparison with the prior
speed implementation, OLED positioning and bounds, and the shared run countdown.
Fielding reported successful hardware operation of the encoders and centered
display. The latest wait-for-speed timing change and desktop communication have
not yet been confirmed by a reported end-to-end hardware test in this session.

The build command is `cmake --build _build/Firmware/default`. Programming the
PIC is a separate step. The Python tests are in `Firmware/tests` and can be run
with `python3` from the Firmware folder.

## Related documents

- [Team update](TEAM_UPDATE.md): what changed and why.
- [Wiring and test guide](TIME_ENCODER.md): connections and expected behavior.
- [Session record](SESSION_CHANGES.md): detailed changes and Linux GUI setup.
- [Decoder comparison](ENCODER_COMPARISON.md): shared-driver comparison.

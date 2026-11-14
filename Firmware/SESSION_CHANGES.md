# Session changes and hardware test guide

This document records the work in this conversation through November 13, 2026.
Baseline: local `master` at `05f029d` (merged speed encoder work). The work is
now being saved on the requested
`feature/time-encoder` branch, including the new files. The team handoff is in
`TEAM_UPDATE.md`, and the overall summary is in `PROJECT_OVERVIEW.md`. No push
or merge to master is part of this handoff.

## Outcome

The centrifuge now has separate speed and duration knobs, a common quadrature
decoder, an optional compact OLED screen, and a run countdown that starts at
target speed. The existing speed-knob button still confirms/starts runs. The
duration knob has no connected button. Hardware feedback from this session
confirmed both knobs and the revised OLED were working well before the most
recent spin-up-gated countdown change, which still needs hardware validation.

## Pin changes and wiring

| Function | PIC signal | Session change |
| --- | --- | --- |
| Speed encoder CLK / A | RA4 | Existing connection retained |
| Speed encoder DT / B | RB5 | Existing connection retained |
| Speed encoder SW | RC0 | Existing active-low confirm/start button retained |
| Timing encoder CLK / A | RA0 | Removed former brake-output assignment; now digital input with pull-up and IOC |
| Timing encoder DT / B | RA2 | Freed former LED assignment; now digital input with pull-up and IOC |
| Timing encoder SW | Unconnected | Not used |
| LED formerly on RA2 | RC2 | Move wire and retain series resistor; initial high level preserved |
| Brake input | RB7 | Retained; brake handling not modified |
| Existing RC6 LED | RC6 | Retained |
| Fan tach | RA5 | Retained |
| Fan PWM | RC3 | Retained |
| OLED SDA / SCL | RB4 / RB6 | Retained |
| UART TX / RX | RC4 / RC5 | Retained |

Pin names are PIC signals, not physical package pin numbers. Bare timing encoder
common goes to ground. An encoder module's VCC goes to the same logic supply as
the MCU, with common ground. The Arduino USB serial bridge uses the same existing
wiring as the successful terminal test; no wiring change is needed for the GUI.

The existing loop toggles RA1 for its status indication even though comments
describe RA1 as the buzzer. That pre-existing mismatch was observed and left
alone. RA2 was initialized high but not toggled by that loop; RC2 preserves this
initialization behavior rather than introducing new LED logic.

## Duration selection

- Default selection remains 60 seconds.
- One timing-knob detent changes selection by 5 seconds.
- Limits are 30 through 120 seconds, inclusive, with bidirectional wrapping:
  `115 -> 120 -> 30 -> 35`, and the reverse sequence when turning back.
- Changes apply immediately while stopped. During a run (including spin-up),
  movement is discarded and is not queued for later.
- No timing-knob pushbutton, new start button or display-driven run state was added.
- Existing preset/UART durations are retained, even outside the knob range.
  On the next physical timing edit, the duration is clamped, rounded down to
  a five-second step, then the detent movement is applied with wrapping.

## Shared driver and original behavior

`include/quadrature.h` contains the hardware-independent decoder. Each knob has
its own state. It counts valid transitions, cancels reversed transitions, drops
invalid two-bit jumps, and consumes byte-counter differences across rollover.
The adapters still own pin reads and individual IOC flags. Both channels of
each knob use rising/falling edge IOC; tach interrupts remain on RA5.

`include/encoder.h` retains its public functions, RPM clamping and button
debounce code. The duplicated speed decoder was replaced with calls to the
shared driver at the user's request. Speed still stages in `encoder_target_rpm`
and clamps to 0..4500 in 100-RPM increments. Existing button confirmation,
preview timeout and starting behavior were not redesigned.

The first implementation used a separate duration decoder and combined input
with display code. It was then refactored to the shared decoder and a separate
display header. The original headers are preserved in `tests/fixtures` for
repeatable regression comparisons. `ENCODER_COMPARISON.md` records that decision
and the memory figures at the time; subsequent UI/timer changes alter the totals.

## OLED changes

Near the top of `include/config.h`:

```c
#define OLED_COMPACT_UI 1
#define TIME_ENCODER_DIRECTION 1
```

`OLED_COMPACT_UI=1` enables compact screens; `0` restores the detailed screens.
Rebuild and flash after changing a macro. Timing direction is independently
configurable as `1` or `-1`. It was moved from the timing header into config and
changed from -1 to 1 after hardware testing found it reversed. It does not
change speed encoder direction or PWM polarity.

Compact rows:

| OLED page | Stopped | Running |
| --- | --- | --- |
| 0 | `TIME 60 s` (selected duration) | `LEFT 60 s` (actual run countdown) |
| 2 | `SET 2500 RPM` | Committed target RPM |
| 4 | `NOW 2450 RPM` | Measured RPM |
| 6 | Normally blank; `CLICK TO SET` while previewing speed | Same existing preview behavior |

`SET*` identifies a speed selection awaiting confirmation. The compact screen
hides the title and drive percentage. Rows are centered in an 18-character
field (108 pixels) with ten-pixel margins. Padding erases old digits inside the
field; long text is truncated to that field rather than wrapping at the edge.
OLED initialization explicitly deactivates hardware scrolling. Detailed mode
keeps its original selected-duration display; compact mode shows remaining time.

The countdown display redraws only on a value/state change. Because the PIC is
8-bit, the display snapshots the shared multi-byte countdown with interrupts
briefly disabled, restoring the prior interrupt state before formatting/I2C.
The countdown and its extern declarations were made volatile for ISR sharing.

## Run timing: intentional change to general logic

This is the one requested functional change to the existing run lifecycle:

1. Local button START or UART START loads the selected duration and starts motor
   control, but the countdown is not yet armed.
2. After a valid tach sample updates filtered RPM, timing arms when nonzero
   measured RPM first reaches the target within +/-50 RPM.
3. Ten subsequent existing Timer1 100-ms ticks decrement the remaining seconds.
   A separate fractional-second counter leaves tach/button timing untouched.
4. The OLED, UART `TIME` telemetry and existing zero-time completion logic use
   the same `time_remaining_s`. The screen does not run a separate timer.

Once timing begins, later speed dips or target changes do not pause/restart it.
Repeated START reloads the full duration and waits for speed again. STOP prevents
further countdown ticks. The existing PWM controller, preset storage, brake
logic and completion path remain otherwise unchanged.

No new hardware timer was configured. The first decrement follows ten existing
100-ms ticks after arming (approximately one second, with up to one tick of
phase uncertainty). If target speed is never reached, timing never arms: no
spin-up timeout or new fault state has been added. Existing shutdown scheduling
and emergency-brake behavior were not redesigned in this session.

## Files changed or added

| File | Purpose of changes |
| --- | --- |
| `include/config.h` | Compact UI toggle; timing direction setting |
| `include/uart.h` | RA0/RA2/RC2 configuration; volatile countdown declaration; UART START uses shared run-timer start helper |
| `include/encoder.h` | Speed adapter uses shared decoder; existing button logic retained |
| `include/i2c_OLED.h` | Compact speed screens, centered bounded row writer, scroll disable at initialization |
| `main.c` | Timing includes/init/IOC dispatch/update/display hooks; conditional title; run-timer ISR/start/at-speed hooks; volatile countdown |
| `include/quadrature.h` | New common decoder |
| `include/time_encoder.h` | New timing input and selection adapter |
| `include/time_encoder_display.h` | New selection/countdown display adapter |
| `include/run_timer.h` | New spin-up-gated run timing helper |
| `tests/` | Host tests and preserved pre-refactor headers |
| `TIME_ENCODER.md` | Wiring and behavior checks |
| `ENCODER_COMPARISON.md` | Shared-driver comparison at refactor time |
| `SESSION_CHANGES.md` | This session record |
| `run_controller.py` | Linux launcher for Aiden's original controller |

These local settings already existed before this session's edits and were
preserved: `FAN_PWM_INVERTED=1`, speed `ENCODER_DIRECTION=-1`, and speed
`ENCODER_EDGES_PER_CLICK=4`. Git shows them as differences from HEAD, but they
were not introduced by the timing encoder work.

## Build and validation

```bash
cmake --build _build/Firmware/default
python3 tests/test_time_encoder.py
python3 tests/test_encoder_regression.py
python3 tests/test_oled_layout.py
python3 tests/test_run_timer.py
```

The latest firmware build and all these tests passed after the run-timer change.
Memory at that point: 7,319/8,192 program words (89.3%), 382/1,024 RAM bytes
(37.3%). Existing conversion/unused-function warnings and read-function
duplication advisories remain. The active firmware outputs are under
`out/Firmware/`. A build saying "no work to do" means it is up to date; it does
not mean the MCU was flashed.

Tests cover both timing directions/layouts, wrap limits, bounce and invalid
transitions, counter rollover, ignored run-time movement, actual OLED glyph
positions/I2C bounds, and run-timer spin-up/restart/stop/display agreement.
Regression checks compare the saved and shared speed implementations over all
eight-sample traces from four initial states, both directions and two/four edges
per detent, plus button samples and interleaved knob activity. Host tests do not
prove electrical performance or MCU interrupt latency. Test simultaneous knobs,
tach and UART traffic, and specifically verify spin-up does not consume duration.

## Launch Aiden's Python controller on Linux

The original file is `../python/centrifuge_controller.py`. It uses Matplotlib,
NumPy and pyserial at 9600 baud, with `COM6` hardcoded. It has not been edited.
`run_controller.py` overrides only its port/baud assignment values in memory.
Everything else, including UI labels and command handlers, is Aiden's code.

From the Firmware directory, create a virtual environment outside the repo:

```bash
python3 -m venv --system-site-packages /tmp/centrifuge-controller-venv
source /tmp/centrifuge-controller-venv/bin/activate
python -m pip install pyserial numpy matplotlib
python run_controller.py --port /dev/ttyACM0 --check
python run_controller.py --port /dev/ttyACM0
```

Use a persistent location instead of `/tmp` if you want to keep the environment
across cleanup/reboots. If Tk is missing, install your distribution's Python Tk
package (Ubuntu/Debian: `python3-tk`). The execution environment used for this
session has NumPy, Matplotlib and Tk but no pyserial and no exposed Arduino
device; a live GUI/serial test must be performed in your desktop terminal.

Close all UART terminals first. To identify a conflicting process:

```bash
sudo fuser -v /dev/ttyACM0
ls -l /dev/serial/by-id/
```

Close the listed application normally. The launcher also accepts a full
`/dev/serial/by-id/...` path if the port number changes. Do not run two serial
clients at once. The launcher does not send START on launch. Opening an Arduino
serial bridge may reset the Arduino, depending on the existing bridge setup.

### Existing controller behavior to account for

- Move the **Manual Trgt** slider to a nonzero speed before **START RUN**.
  START transmits the slider's current target first, so it can overwrite a
  speed chosen on the physical knob. At its initial zero, the existing firmware
  START fallback uses 1000 RPM.
- You can use the physical timing knob to set duration while stopped, then
  use GUI START; it does not send a duration in that path.
- **Save P1/P2** transmits preset RPM and duration. Save before loading: the GUI's
  displayed default presets are not automatically sent at startup.
- **RUN PRESET 1** currently loads only; its START command is commented out.
  **RUN PRESET 2** loads and immediately starts. For a straightforward first
  GUI test, save P2 with a suitable nonzero RPM and 30 seconds, then run P2.
- GUI P2's default is 300 seconds, outside the timing knob's 30..120 range;
  firmware preserves preset durations until a physical timing edit.
- **STOP / RAMP DN** sends STOP; the label does not establish a controlled ramp.
- `STAGE=1` now covers both spin-up and countdown, although Aiden's GUI label
  says "RUNNING / COUNTDOWN ACTIVE". `TIME` staying constant during spin-up is
  expected. No new stage telemetry or changes to his labels were introduced.
- Existing firmware suppresses its regular telemetry during the speed preview
  hold, so GUI readings can temporarily lag while turning the speed knob.

Suggested test: select 30 seconds on the timing knob, set a reachable target
with the GUI slider, press START, observe TIME holding during spin-up and then
decreasing once per second near target RPM, and test STOP. After that, compare
simultaneous knob use with ordinary slider/preset traffic before stress testing.

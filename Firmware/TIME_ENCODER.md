## Integration with master

Both knobs now use `include/encoder.h`, with implementation in `include/encoder.c`.
`encoder_init()` initializes both knobs. The timing knob on RA0/RA2 updates
`config_get_duration()` / `config_set_duration()` from the shared state module.
`centrifuge_start()` snapshots that setting into the active run configuration.
Movement while RUNNING is discarded. The range remains 30–120 seconds in
five-second wrapping steps. The OLED shows the staged time when stopped and
`time_remaining_s` while running.

Master owns the countdown: it begins in CENTRIFUGE_RUNNING, without the former
at-speed gate. The old independent run_timer.h is removed. The CMake user.cmake
adds master's separate encoder, state, UART, and I2C source files to the build.
The notes below describe the earlier implementation where they differ.

# Timing encoder wiring and test

Use PIC signal names below; locate the matching pins for your board/package.
Power off before moving connections. Remove the old brake-output connection
from RA0 and move the former RA2 LED connection to RC2, retaining its resistor.

| Timing encoder connection | PIC connection |
| --- | --- |
| CLK / A | RA0 |
| DT / B | RA2 |
| GND / common | MCU ground |
| + / VCC, if present | MCU VDD (same logic supply) |
| SW | Leave disconnected |

The two signals have internal weak pull-ups enabled. For a bare encoder, connect
its common terminal to ground. Keep the existing speed encoder on RA4/RB5,
its button on RC0, and the active-low brake input on RB7. RC6's existing LED
configuration is preserved. RC2 replaces the old RA2 LED output, including its
initial high level; the existing loop's RA1 indication is unchanged.

## Expected behavior

- Power-up selection is the existing 60 seconds.
- While stopped, each detent immediately selects 5 seconds more or less.
- 120 seconds plus one step wraps to 30; 30 minus one step wraps to 120.
- With `OLED_COMPACT_UI` set to 1 near the top of `include/config.h`, the OLED
  shows `TIME` on page 0, `SET` RPM on page 2 and `NOW` (measured RPM) on page 4.
  Compact rows are centered in an 18-character field with 10-pixel margins.
  Old characters are overwritten inside that field, preventing text wrap.
  While editing speed, `SET*` and `CLICK TO SET` identify an unconfirmed value.
  The title and drive percentage are hidden. Set the macro to 0 and rebuild to
  restore the detailed screens, including `SET TIME` on page 1.
  Compact mode shows `TIME` (selected seconds) while stopped and `LEFT`
  (remaining seconds) while running, using the existing one-second countdown.
  At completion/stop it returns to the selected duration. Detailed mode keeps
  its selected-duration readout. Existing serial `TIME` is the remaining time.
- Use the original speed knob and its button as before. After changing speed,
  the first press confirms it; another press starts while stopped. The existing
  preview timeout can also make a press start directly. Timing changes do not
  alter this existing behavior or its timeout.
- While running, timing-knob movement is discarded. It does not change the
  selection or countdown, and is not applied after stopping.
- Both local and UART START load the selected duration and begin spin-up.
  Countdown waits until nonzero measured RPM first reaches the target within
  +/-50 RPM. The full selected time remains displayed during spin-up. Once
  counting starts, later RPM dips or target changes do not pause/restart it.
  Repeated START reloads the duration and waits for speed again. If target speed
  is never reached, spin-up continues; no spin-up timeout is added.
  The timer uses ten existing 100 ms Timer1 ticks per second with an independent
  phase counter. The OLED and run completion use the same `time_remaining_s`.
- UART/preset loading retains existing behavior, including durations outside
  the knob's range. A subsequent physical edit clamps to 30..120, rounds down
  to a 5-second step, then applies the movement with wrapping.

## Hardware checks

1. Build and flash the firmware; check `SET TIME` initially reads 60 seconds.
2. Turn slowly both ways. Confirm 5 seconds per detent and no changes at rest.
3. Test both wrap points: 115 -> 120 -> 30 -> 35, then reverse.
4. Select 30 seconds, choose a nonzero speed, and use the existing button to
   confirm/start. Verify `LEFT`/UART `TIME` stays at 30 through spin-up, then
   counts down after measured RPM reaches the target within +/-50 RPM.
5. Turn the timing knob during the run. Confirm the selection stays fixed and
   the run finishes normally. Once stopped, check there are no queued changes.
6. Repeat with both encoders moving and UART traffic. Verify speed confirmation,
   measured RPM, brake behavior, and relocated LED operation remain as before.

If direction feels reversed, switch `TIME_ENCODER_DIRECTION` between `1` and `-1`
near the top of `include/config.h`, rebuild and flash. The default is now `1`,
reversing the previous hardware-test setting. It is independent of speed-knob
direction and `FAN_PWM_INVERTED`. If two detents produce one change, change
`TIME_ENCODER_EDGES_PER_CLICK` from 4 to 2.

## Integration and verification

`include/quadrature.h` is the shared hardware-independent decoder. Each encoder
has its own state instance. `include/encoder.h` retains the speed pin setup,
RPM limits and unchanged button debounce API. `include/time_encoder.h` owns the
timing pin setup and idle-only duration settings; it has no display dependency.
`include/time_encoder_display.h` owns the redraw-on-change readout and has no
decoding or setting logic. `main.c` calls the timing update and display functions
separately. Speed confirmation, presets and motor control are unchanged.
Both START paths call `run_timer_start`; Timer1 calls `run_timer_tick_100ms`,
and valid tach processing calls `run_timer_check_speed` after updating RPM.

Run these host checks:

```sh
python3 tests/test_time_encoder.py
python3 tests/test_encoder_regression.py
python3 tests/test_run_timer.py
```

The first checks both timing directions, wrap boundaries, invalid transitions,
bounce, counter rollover, ignored running movement and OLED redraw behavior.
The second compares the actual refactored headers against the saved original
headers in `tests/fixtures`, including all eight-sample speed traces from all
four initial states, two/four edges per click, both speed directions, long
rotations, button events and interleaved timing/speed activity. The fixture
headers are reference copies for testing, not firmware includes.

These tests do not simulate electrical signals, MCU instruction timing or
interrupt latency; perform the hardware checks above as well.

Build firmware with `cmake --build _build/Firmware/default`.
See `ENCODER_COMPARISON.md` for the before/after decision and measured size.

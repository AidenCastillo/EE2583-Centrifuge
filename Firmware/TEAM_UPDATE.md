# Duo encoder integration and hardware test report

Branch: `duo-encoder`

Updated: November 14, 2026

## Integration with master

This branch includes master through `0aa8006` and adapts the second rotary
encoder to master's shared run configuration and state machine.

Both knobs have one public interface, `include/encoder.h`, and one implementation,
`include/encoder.c`, following master's separation of declarations and code.
The separate `time_encoder.h` has been removed. Each knob has its own decoding
state and uses the shared quadrature decoder. Display formatting stays separate
in `include/time_encoder_display.h`.

The speed knob edits the shared speed setting. The timing knob edits the shared
duration through `config_get_duration()` and `config_set_duration()`.
`centrifuge_start()` copies the settings into the active run configuration.
The timing knob selects 30–120 seconds in wrapping five-second steps. Movement
while RUNNING is discarded rather than applied after stopping.

Master owns the run states and countdown. The countdown starts when the run
enters RUNNING; the earlier branch's independent wait-until-at-speed timer has
been removed. Master's UART command protocol is retained.

## Hardware results reported by Fielding

Both encoder controls have been exercised on the physical setup and were
reported to work well after integration with master. UART telemetry from the
PIC to the Linux laptop remains readable while the controls are adjusted.
No interference with UART reading was observed during those manual checks.
This is an observation from the tests performed, not a claim that every possible
simultaneous-input or sustained-load case has been tested.

UART commands from the laptop to the PIC are **not working on Fielding's setup**:
commands such as `STATUS` produce no reply or observed setting change, while
outgoing telemetry continues to work. The Linux serial port used is
`/dev/ttyACM0`. The root cause has not been established, and this report does
not attribute it to either contributor. Further UART diagnosis is left to the
teammate responsible for that code. Hardware START/STOP through UART and Android
hardware control are therefore not verified.

## UART software investigation

The receive ISR, command parser, UART setup, and RC4/RC5 UART routing match
master; encoder integration did not change those paths. Host tests exercise the
actual ISR and command-handler code from both `origin/master` and the working
branch. Both pass command reception and dispatch for speed/time settings,
START, STATUS, STOP, RESET, and recovery after a simulated receive overrun.
These register-mock tests cannot establish whether bytes reach the real PIC RX
pin or reproduce all interrupt timing on hardware.

Master commit `8fa188a` changed the speed command from `TARGET:1000` to
`SET SPEED 1000`. Current commands require a carriage return or newline.
Old commands are silently ignored. `STATUS` is supported in the current code,
so the reported lack of a STATUS reply still needs investigation.

## Latest display correction

Fielding reported a leftover seconds letter on the countdown row. The latest
build removes the seconds suffix entirely: labels are now `TIME 60` and
`LEFT 59`. Every centered row redraw overwrites all 128 columns, including the
margins, to erase old letters and digits. Tests begin with stale pixels across
the row and check the rendered output through countdown digit changes.

This latest display correction is software-tested and built, but still needs
confirmation after flashing the new image to the board.

## Software validation

The following checks pass:

- `python3 tests/test_time_encoder.py`
- `python3 tests/test_encoder_regression.py`
- `python3 tests/test_oled_layout.py`
- `python3 tests/test_run_timer.py`
- `python3 tests/test_uart.py`
- XC8 firmware build for PIC16F1829

The CMake override in `cmake/Firmware/default/user.cmake` includes master's
separate encoder, state, UART, and I2C source files. Timing encoder wiring is
RA0 for CLK and RA2 for DT; the former RA2 LED moves to RC2. The existing speed
knob and UART signal assignments are retained.

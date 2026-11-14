# Timing encoder update for the team

**Branch:** `feature/time-encoder`

**Updated:** November 13, 2026

This update adds a second rotary encoder for run duration, makes the OLED easier
to read, and makes the timed portion of a run begin after the motor reaches its
selected speed. The goal was to extend the working controls without replacing
the existing button handling or motor controller. Software checks and the hardware feedback
described below were used to assess the changes.

## What the operator will notice

The speed knob still selects speed in 100-RPM steps. Its existing button still
confirms the speed and starts the run using the same behavior as before.

The second knob selects duration in five-second steps, from 30 seconds to two
minutes. It wraps in both directions: one step above 120 seconds selects 30,
and one step below 30 selects 120. Duration changes take effect immediately
while stopped. Turning the timing knob during a run does nothing, and those
turns are not applied after the run ends. Its pushbutton is not connected.

The compact OLED screen now shows selected time while stopped, time left while
running, selected speed, and measured speed. `SET*` marks a speed that has not
yet been confirmed. Text is centered with margins, and each update clears old
digits so values do not run into the edge of the display. The older detailed
screen is still available through a setting in `config.h`.

## When the countdown starts

Previously, the run duration started counting down immediately after START.
It now waits until measured speed is within 50 RPM of the target, then counts
down the full selected duration. Spin-up therefore does not use up the intended
run time. The screen and the decision to end the run use the same countdown.
This works for both the physical start button and START from the computer.

Once the countdown starts, a later speed dip does not pause it. Pressing START
again reloads the duration and waits for speed again. If the motor never reaches
the target, the countdown does not begin. An automatic spin-up timeout has not
been added; that remains a team decision and follow-up task.

## Wiring changes

| Connection | PIC signal |
| --- | --- |
| New timing knob CLK / A | RA0 |
| New timing knob DT / B | RA2 |
| New timing knob common / ground | MCU ground |
| New timing knob switch | Leave disconnected |
| LED previously on RA2 | Move to RC2, keeping its resistor |
| Existing brake input | Keep on RB7 |

RA0 was the old brake **output** assignment. That output was removed to free
the pin; the brake **input** on RB7 was retained. The speed knob, its button,
OLED, tachometer, motor PWM and serial wiring otherwise stay as before.
These are signal names, not physical pin numbers. The full pin table is in
[the wiring guide](TIME_ENCODER.md).

## How this fits with the existing work

Both knobs now share one decoding routine, with separate state for each knob.
That avoids maintaining two copies of the same logic. The timing display is
separate from the timing input, so changing the screen does not require changing
how the knob works.

Aiden's existing button logic, motor-control calculations, preset storage and
brake handling were retained. The main program gained the small connections
needed to read the timing encoder and draw its value. The requested change to
when run timing begins also required updating both START paths and the existing
timer handling. It is a change to run behavior, not just a display change.

The Python desktop controller itself was not edited. A Linux launcher was added
so it can use the existing Arduino serial bridge on `/dev/ttyACM0` instead of its
hardcoded Windows port. Opening the application does not send START.

## Settings the team may need

Near the top of `include/config.h`:

- `OLED_COMPACT_UI`: `1` selects the compact screen; `0` restores the detailed
  screen. Remaining time is shown in compact mode.
- `TIME_ENCODER_DIRECTION`: switch between `1` and `-1` if the timing knob turns
  the wrong way. The current setting is `1` after hardware feedback.

Rebuild and program the PIC after changing either setting. PWM inversion and
the speed knob's direction settings are independent of the timing direction.

## What has been checked

The firmware builds, and software tests cover knob direction, wrapping, contact
bounce, separate operation of both knobs, countdown behavior and display bounds.
The shared speed decoder was also compared against the previous implementation
using the same input sequences and button samples.

Fielding reported that the knobs and the centered display were working well on
hardware. The latest change that waits for target speed before counting down
still needs confirmation on the actual motor. Desktop-controller communication
and simultaneous serial/knob stress testing also need to be recorded.

See [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md) for the overall project summary and
[SESSION_CHANGES.md](SESSION_CHANGES.md) for the detailed change record and Linux
controller launch instructions.

# Encoder implementation comparison

The shared decoder version is selected for the next hardware test. It removes
duplicated decoding logic and separates timing input from display work while
preserving the existing speed encoder API and button/run behavior.

| Property | Before this refactor | Selected shared version |
| --- | --- | --- |
| Quadrature decoding | Separate copies for speed and time | One implementation, independent state for each knob |
| Timing header dependencies | PIC registers, decoder, settings, OLED, formatting | PIC registers, shared decoder, settings |
| Timing display | Inside timing service | Separate display-only header |
| Main-loop timing hooks | One combined service call | One update call and one display call |
| Program memory | 7,309 / 8,192 words (89.2%) | 7,337 / 8,192 words (89.6%) |
| Data memory | 381 / 1,024 bytes | 389 / 1,024 bytes |
| Button, START/STOP, countdown, UART and PWM code | Existing implementation | Unchanged |

Measurements use the same installed XC8 3.10 toolchain and project configuration.
The compiler reports that the license falls back to optimization level 2.
Pointer-based decoder instances cost 28 additional program words and 8 RAM bytes
overall versus the original separate implementation. This small increase is
acceptable for the clearer ownership and common, regression-tested decoder.
It does not establish equal execution time: interrupt latency remains a hardware
test item, and the selected build leaves 855 program words free.

`quadrature.h` receives two-bit states, counts completed clicks and handles byte
counter rollover. It knows nothing about pins, seconds, RPM, buttons or displays.
Its transition rule uses old CLK/new DT equality for valid single-bit changes;
regression tests compare this against the original explicit state sequences.
Pin adapters clear their own flags and apply their own behavior: speed clamps
at 0..4500 RPM, while timing wraps 30..120 seconds in five-second increments and
discards movement during runs. GPIO assignments and direction defaults remain
the same as the pre-refactor timing-encoder version.

## Validation and preserved copies

- The timing behavioral tests pass with directions -1 and +1.
- Original-versus-shared speed comparisons pass for directions -1/+1 and
  two/four edges per click. Each configuration tests every possible eight-sample
  state trace from each of the four initial states (262,144 traces), plus long
  rotations, RPM bounds, byte counter wraps and 10,000 button samples.
- Another 100,000 interleaved timing/speed samples per configuration compare
  the two implementations, including run transitions and displayed duration.
- The firmware compiles and links. Existing conversion/unused-function warnings
  and compiler read-function duplication advisories remain.
- Host tests use mocked registers. Electrical behavior, interrupt timing and
  simultaneous encoder/tach/UART responsiveness still require hardware testing.

The original encoder implementations are preserved under `tests/fixtures` for
repeatable comparisons; indentation in the speed reference was normalized. The full pre-refactor snapshot, including the old ELF,
was also saved for this session at `/tmp/encoder-before-refactor-yokrwc7b`.
The active `out/Firmware/default.elf` and `.hex` are the shared-driver build.

This comparison was originally performed before creating a feature branch.
The selected version is now being saved on `feature/time-encoder`; see
`TEAM_UPDATE.md` and `PROJECT_OVERVIEW.md` for the handoff. Pre-existing local PWM
polarity and speed encoder calibration settings were retained.

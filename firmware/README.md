# REACHER — Arduino Firmware

**Operant conditioning controller firmware for Arduino Mega 2560 (ATmega2560)**

> Firmware source lives in the [`reacher`](https://github.com/Otis-Lab-MUSC/reacher) repo under `firmware/`. Compiled hex artifacts are committed to `src/reacher/hex/<board>/` and shipped in the `reacher` PyPI wheel. (The former standalone `Otis-Lab-MUSC/reacher-firmware` repo is archived.)

[![Version](https://img.shields.io/badge/version-2.4.0-blue)](https://github.com/Otis-Lab-MUSC/reacher)
[![Platform](https://img.shields.io/badge/platform-Arduino%20Mega%202560-teal)](https://www.arduino.cc/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Changelog](https://img.shields.io/badge/changelog-CHANGELOG.md-orange)](CHANGELOG.md)
[![Phoxel Workbench](https://img.shields.io/badge/Phoxel_Workbench-member-orange)](https://github.com/Otis-Lab-MUSC)

*Written by*: Joshua Boquiren

[![](https://img.shields.io/badge/@thejoshbq-grey?style=flat&logo=github)](https://github.com/thejoshbq)

---

## Overview

This repository contains Arduino C++ firmware implementing behavioral paradigms for head-fixed rodent operant conditioning experiments. Each paradigm is compiled into a standalone `.hex` file that can be uploaded to an Arduino via the REACHER frontend UI or manually via `arduino-cli`/`avrdude`.

**Paradigms:**
- **Fixed Ratio (FR)** — reward after N active lever presses (MEGA only)
- **Progressive Ratio (PR)** — reward threshold increases by a configurable step after each delivery (MEGA only)
- **Variable Interval (VI)** — reward available during a random window within each fixed interval (MEGA only)
- **Omission** — reward delivered after the animal withholds pressing for a specified duration (MEGA only)
- **Pavlovian** — classical conditioning with CS+/CS- trials, cues, and probabilistic reward delivery (MEGA only)
- **Lite variants (FR_LITE, PR_LITE, VI_LITE, OMISSION_LITE)** — UNO-compatible builds of the four operant paradigms without two-photon sync (Microscope/SLM); all other devices and commands identical to their base paradigm

Pavlovian has no lite variant: stripped of Microscope and SLM it still needs 32450 B against the UNO's 32256 B limit, so it remains MEGA-only.

---

## Role in the REACHER Ecosystem

The firmware is the embedded hardware layer. It directly controls all peripheral devices (levers, syringe pumps, tone cues, optogenetic lasers, lick detection circuits, and microscope synchronization triggers) and communicates with the Python backend over USB serial using JSON messages at 115200 baud.

```
Arduino Firmware ◄──USB Serial (115200 baud)──► Python Backend ◄──► React Frontend
   (firmware/)          JSON messages                (server/)       (web/)
```

The firmware receives configuration commands from the backend, executes behavioral paradigms autonomously, and streams all events (lever presses, pump activations, lick detections, frame timestamps) back in real time.

---

## Hardware Requirements

| Component | Description |
|---|---|
| Arduino Mega 2560 | ATmega2560 microcontroller |
| USB cable | Type-A to Type-B for serial connection |
| Levers | Two momentary switches (right-hand and left-hand) |
| Syringe pumps | Two relay-driven pumps (primary and secondary) |
| Tone speakers | Two speakers for auditory cues (PWM-driven) |
| Laser | Optogenetic laser module (PWM, up to 40 Hz square-wave) |
| Lick circuit | Capacitive or resistive lick detection circuit |
| Microscope | Two-photon microscope with TTL trigger input and frame timestamp output |

---

## Pin Configuration

All pin assignments are defined in `libraries/REACHERDevices/src/Pins.h`:

| Pin | Constant | Direction | Description |
|---|---|---|---|
| 2 | `PIN_MICROSCOPE_TS` | INPUT (INT0) | Microscope frame timestamp — rising-edge ISR captures frame times |
| 3 | `PIN_CUE` | OUTPUT (PWM) | Primary tone cue speaker |
| 4 | `PIN_PUMP` | OUTPUT | Primary syringe pump relay |
| 5 | `PIN_LICK_CIRCUIT` | INPUT_PULLUP | Lick detection circuit |
| 6 | `PIN_LASER` | OUTPUT (PWM) | Optogenetic laser |
| 7 | `PIN_CUE_2` | OUTPUT (PWM) | Secondary tone cue speaker |
| 8 | `PIN_PUMP_2` | OUTPUT | Secondary syringe pump relay |
| 9 | `PIN_MICROSCOPE_TRIG` | OUTPUT | Microscope trigger pulse (50 ms HIGH) |
| 10 | `PIN_LEVER_RH` | INPUT_PULLUP | Right-hand lever |
| 13 | `PIN_LEVER_LH` | INPUT_PULLUP | Left-hand lever (note: shares the onboard LED line; INPUT_PULLUP validated but revisit if reads are unstable) |
| 22 | `PIN_AUX` | OUTPUT | AUX TTL output (tail-shock box input), Mega only, in the fr, vi and pr sketches. Default pin, remappable at runtime with `AUX_SET_PIN` (1476); every other pin setter refuses the AUX pin. Driven HIGH for the pulse width, never lengthened: a reward during a pulse makes no draw and logs `SHOCK_SUPPRESSED` with `"reason":"pulse_active"`. The line then rests LOW at least 10 ms (`AUX_MIN_GAP_MS`) from when it went LOW, by pulse end or force-off; a reward in that gap is suppressed the same way. Forced LOW on session start and end, pause, test-mode toggle, disarm, pin change, IDENTIFY and `*IDN?`. Fit a pull-down on the box input: pins float during reset/flash |

---

## Paradigms

### Fixed Ratio (FR)

**Description:** The animal must complete N active lever presses to earn a reward. Each reward delivery consists of a cue tone, a pump infusion, and an optional laser pulse, followed by a timeout period during which presses are logged but not reinforced.

**Press classifications:**
- `ACTIVE` — press on the reinforced lever outside the timeout period; counted toward the ratio
- `TIMEOUT` — press during the timeout period; logged, but never reaches the
  trigger, so it does not count toward the ratio. Which presses open that period
  depends on the timeout mode below
- `INACTIVE` — press on the non-reinforced lever

**Default configuration** (`fr/Config.h`) — the board ships blank: every value
below is `0` until explicitly configured, so arming a device produces no
observable output (no tone, no infusion, no laser pulse) until it is set:

| Parameter | Default | Description |
|---|---|---|
| Ratio | 1 | Number of active presses required per reward |
| Cue frequency | 0 Hz | Primary tone frequency |
| Cue duration | 0 ms | Tone duration |
| Pump duration | 0 ms | Infusion duration |
| Laser frequency | 0 Hz | Laser oscillation frequency |
| Laser duration | 0 ms | Laser pulse duration |
| Timeout | 0 ms | Post-reward timeout interval |
| Timeout mode | 0 | When the timeout starts — `0` = every ACTIVE press, `1` = reward-triggering press only |
| Cue/Pump/Laser onset delay | 0 ms | Delay from press onset to each device's own activation |

**Timeout mode** (`LEVER_RH_SET_TIMEOUT_MODE` 1077 / `LEVER_LH_SET_TIMEOUT_MODE`
1377) selects *when* the timeout window is armed. It is scheduler-wide, not
per-lever: both codes write the same flag, exactly as 1074/1374 both write the
single timeout interval, so the last write wins.

- **Mode `0` (default, legacy behavior).** Every ACTIVE press arms the window.
  Because a TIMEOUT-classified press never reaches the trigger, it is not
  counted toward the ratio — so with ratio > 1 and a non-zero timeout the
  animal must space **every** press by at least the timeout interval to earn
  anything. With the shipped FR default of `0 ms` this is inert; it only bites
  on rigs configured with a non-zero timeout.
- **Mode `1`.** Only a press that actually fires the reward chain arms the
  window, so intermediate presses toward the ratio count normally and the
  post-reward lockout is unchanged.

**Reward chain:** Cue, Pump, and Laser each fire at `press onset + their own
onset delay` (`CUE_SET_ONSET_DELAY` 377 / `PUMP_SET_ONSET_DELAY` 477 /
`LASER_SET_ONSET_DELAY` 673) — no device's timing is relative to another
device's duration or onset. To make the pump fire right after the cue tone
ends, set the pump's onset delay equal to the cue's duration.

---

### Progressive Ratio (PR)

**Description:** Like Fixed Ratio, but the press threshold increases by a configurable step after each reward delivery using arithmetic progression (e.g., 1, 2, 3, 4... with step=1).

**Press classifications:** Same as FR (ACTIVE, TIMEOUT, INACTIVE).

**Additional configuration:**

| Parameter | Default | Description |
|---|---|---|
| PR step | 1 | Arithmetic increment added to the threshold after each reward |

All other defaults are the same as FR. The threshold increases as: `threshold += step` after each reward.

Timeout mode (1077/1377) applies here too, and matters more than in FR: PR ships
a 20000 ms timeout (`pr/Config.h`), and the thresholds grow, so in mode `0` every
press of a rising threshold must be spaced by ≥ 20 s.

---

### Variable Interval (VI)

**Description:** A fixed-length interval contains a randomly placed availability window. A lever press during the availability window triggers the reward. Presses outside the window are logged but not reinforced.

**Press classifications:** Same as FR (ACTIVE, TIMEOUT, INACTIVE).

**Additional configuration:**

| Parameter | Default | Description |
|---|---|---|
| VI interval | 15000 ms | Total interval length (window is placed randomly within it) |

The availability window start and end positions are sampled uniformly within each interval. After a reward or interval expiry, a new interval begins with a new random window.

Timeout mode (1077/1377) applies here too. VI also ships a 20000 ms timeout
(`vi/Config.h`), and in mode `0` the cost is a missed reward rather than a slow
one: an ACTIVE press just before a window opens locks the lever out, so presses
inside the window classify TIMEOUT, never reach the trigger, and the window
expires unclaimed. Mode `1` leaves the lever open until a reward actually fires.

---

### Omission

**Description:** The animal is rewarded for *withholding* lever presses. If no active press occurs for the specified duration, the reward fires. Any active press resets the absence timer. There is no timeout period.

**Press classifications:**
- `ACTIVE` — press on the reinforced lever; resets the absence timer
- `INACTIVE` — press on the non-reinforced lever

**Configuration:**

| Parameter | Default | Description |
|---|---|---|
| Omission interval | 20000 ms | Duration of press absence required to trigger reward |
| Cue frequency | 8000 Hz | Primary tone frequency |
| Cue duration | 1600 ms | Tone duration |
| Pump duration | 2000 ms | Infusion duration |
| Laser frequency | 40 Hz | Laser oscillation frequency |
| Laser duration | 5000 ms | Laser pulse duration |
| Timeout | 0 ms | No timeout in omission paradigm |

**Reward chain:** Cue (immediate) → Pump (immediate) → Laser (immediate)

---

### Pavlovian (Classical Conditioning)

**Description:** A trial-based paradigm with CS+ and CS- trials. CS+ trials present a continuous tone followed by reward delivery. CS- trials present a pulsed tone with no reward (by default). Trial order is randomized using Fisher-Yates shuffle with a constraint of no more than 3 consecutive same-type trials. Inter-trial intervals (ITI) are sampled from a clamped exponential distribution.

This paradigm uses a dedicated `PavlovianScheduler` state machine (not the shared `Scheduler` engine) with five phases: `IDLE` → `ITI` → `CUE_ON` → `TRACE` → `REWARD`.

**Lever behavior:** Both levers are set as reinforced. Presses are logged as ACTIVE but do not affect trial progression or reward delivery.

**No laser device** is used in the Pavlovian paradigm.

**Default configuration** (`pavlovian/pavlovian.ino`):

| Parameter | Default | Command Code | Description |
|---|---|---|---|
| CS+ count | 50 | 208 | Number of CS+ trials |
| CS- count | 50 | 209 | Number of CS- trials |
| CS+ frequency | 12000 Hz | 210 | Tone frequency for CS+ |
| CS- frequency | 3000 Hz | 211 | Tone frequency for CS- |
| CS+ reward probability | 100% | 206 | Probability of reward on CS+ trials |
| CS- reward probability | 0% | 207 | Probability of reward on CS- trials |
| Counterbalance | false | 212 | Swap CS+ and CS- cue assignments |
| Cue duration | 2000 ms | 213 | Duration of conditioned stimulus |
| Trace interval | 1000 ms | 214 | Delay between CS offset and reward |
| Consumption period | 3000 ms | 215 | Time allowed for reward consumption |
| ITI mean | 30000 ms | 216 | Mean inter-trial interval |
| ITI min | 10000 ms | 217 | Minimum ITI |
| ITI max | 90000 ms | 218 | Maximum ITI |
| Pulse config | 200/200 ms | 219 | CS- pulsed tone ON/OFF durations |

---

## Shared C++ Library (REACHERDevices)

All paradigms share a common device library at `libraries/REACHERDevices/` (v2.0.0, `avr` architecture).

### Class Hierarchy

```
Device (base)
├── SwitchLever    — Lever monitoring with debounce, press classification, timeout tracking
├── Cue            — Tone generation via Arduino tone(), continuous or pulsed modes
├── Pump           — Relay-driven syringe pump activation
├── Laser          — PWM laser with contingent/independent modes, square-wave oscillation
└── LickCircuit    — Lick detection with debounce and event logging

Microscope (standalone) — Frame timestamp capture via INT0 ISR + trigger pulse output

Scheduler          — Contingency engine for operant paradigms (FR, PR, VI, Omission)
├── Trigger        — Event sources: PRESS_COUNT, ABSENCE_TIMER, AVAILABILITY_WINDOW, MANUAL
├── Chain          — Ordered sequence of Actions (up to 6 steps)
├── Action         — ACTIVATE_DEVICE, SET_TIMEOUT, RESET_TRIGGER, NONE
└── PendingAction  — Time-delayed action execution queue (up to 8 pending)

PavlovianScheduler — Trial-based state machine for classical conditioning (standalone)

DeviceSet          — Struct grouping all device pointers for helper functions
```

### Key Classes

**Device** (base class) — `Device.h`
- Constructor: `Device(int8_t pin, uint8_t mode, const char* device)`
- Common interface: `ArmToggle(bool)`, `SetOffset(uint32_t)`, `Pin()`, `Armed()`

**SwitchLever** — 20 ms debounce, press/release callbacks, active/inactive/timeout classification

**Cue** — Uses Arduino `tone()` (Timer2). Supports continuous and pulsed modes (for CS- in Pavlovian)

**Pump** — Drives relay HIGH for the configured infusion duration

**Laser** — Two modes: `CONTINGENT` (fires only via chain trigger) or `INDEPENDENT` (free-running square-wave cycle). Frequency of 1 Hz = continuous ON; >1 Hz = oscillation

**LickCircuit** — 20 ms debounce, logs lick events with start/end timestamps

**Microscope** — Manages two pins: trigger output (50 ms HIGH pulse) and INT0 ISR for frame timestamp capture

### Scheduler (Operant Paradigms)

The `Scheduler` class implements a trigger-chain-action system for the four operant paradigms:

**Trigger types:**
| Type | Paradigm | Description |
|---|---|---|
| `PRESS_COUNT` | FR, PR | Fire chain after N active presses |
| `ABSENCE_TIMER` | Omission | Fire chain after N ms with no active press |
| `AVAILABILITY_WINDOW` | VI | Fire chain if pressed during random window |
| `MANUAL` | All | Fire chain via serial test command |

**Action types:**
| Type | Description |
|---|---|
| `ACTIVATE_DEVICE` | Call `device->Activate()` with offset delay |
| `SET_TIMEOUT` | Set lever timeout end time |
| `RESET_TRIGGER` | Reset trigger press count to zero |
| `NONE` | No-op placeholder |

### Press Classification

| Class | Description |
|---|---|
| `ACTIVE` | Press on reinforced lever outside timeout — counted toward trigger |
| `INACTIVE` | Press on non-reinforced lever |
| `TIMEOUT` | Press during post-reward timeout period |

---

## Serial Protocol

| Parameter | Value |
|---|---|
| Baud rate | 115200 bps |
| Timeout | 10 ms |
| Format | Newline-delimited JSON (CR-LF) |
| Identification | `*IDN?` query → JSON response with sketch, version, baud rate |

### Event levels (firmware → backend)

| Level | Meaning |
|---|---|
| `000` | Configuration dump (firmware identification, device settings) |
| `001` | State changes (arm/disarm notifications) |
| `006` | Error messages |
| `007` | Behavioral events (presses, infusions, licks, device activations) |
| `008` | Microscope frame timestamps |
| `009` | SLM timestamps |

### Identification response format

```json
{
  "level": "000",
  "device": "CONTROLLER",
  "sketch": "fr.ino",
  "version": "v2.0.0",
  "baud_rate": 115200,
  "schedule": "FIXED_RATIO"
}
```

### Command codes (backend → firmware)

| Range | Target | Key Codes |
|---|---|---|
| 100–105 | Controller | SESSION_END (100), SESSION_START (101), IDENTIFY (102), TEST_CHAIN (103), TEST_MODE (104), SESSION_PAUSE (105) |
| 201–220 | Session setup | SET_RATIO (201), SET_PARADIGM (202), SET_OMISSION_INTERVAL (203), SET_VI_INTERVAL (204), SET_PR_STEP (205), Pavlovian params (206–219), SET_TRACE_INTERVAL (220) |
| 300–382 | Cue | Primary: ARM (301), DISARM (300), TEST (303), FREQ (371), DUR (372). Secondary: ARM (311), DISARM (310), TEST (313), FREQ (381), DUR (382) |
| 400–482 | Pump | Primary: ARM (401), DISARM (400), TEST (403), DUR (472). Secondary: ARM (411), DISARM (410), TEST (413), DUR (482) |
| 500–501 | Lick circuit | DISARM (500), ARM (501) |
| 600–682 | Laser | ARM (601), DISARM (600), TEST (603), FREQ (671), DUR (672), CONTINGENT (681), INDEPENDENT (682) |
| 900–903 | Microscope | DISARM (900), ARM (901), TEST (903) |
| 1000–1081 | Right lever | ARM (1001), DISARM (1000), TIMEOUT (1074), RATIO (1075), TIMEOUT_MODE (1077 — scheduler-wide), INACTIVE (1080), ACTIVE (1081) |
| 1300–1381 | Left lever | ARM (1301), DISARM (1300), TIMEOUT (1374), RATIO (1375), TIMEOUT_MODE (1377 — same flag as 1077), INACTIVE (1380), ACTIVE (1381) |
| 1400–1485 | AUX TTL output (Mega fr, vi and pr; IDN `caps:"aux"`) | DISARM (1400), ARM (1401; also refused while reward chain 0 has no AUX step), TEST (1403; refused during a session, paused included, with `AUX_SESSION_ACTIVE`, and during a pulse or its 10 ms low gap with `AUX_PULSE_ACTIVE`), DUR (1472, 1–5000 ms; unconfigured at power-on, ARM and TEST refused until set), PIN (1476, clamped 2–53), ONSET_DELAY (1477), MODE (1480: 0 independent, 1 block), PROBABILITY (1481, 0–100), BLOCK_K (1482), BLOCK_N (1483, 1–100), SEED (1484, 0 = auto), TEST_FIRE (1485) |

---

## Compiling

### Prerequisites

- `arduino-cli` installed and on your PATH
- Arduino AVR board package: `arduino-cli core install arduino:avr`
- ArduinoJson library (not vendored in `libraries/`): `arduino-cli lib install ArduinoJson@7.4.3`.
  The committed hex is built against 7.4.3; `compile.sh` refuses to run without ArduinoJson and
  warns on any other version.

### Compilation

```bash
cd reacher/firmware
./compile.sh
```

The script compiles all paradigms using the local `libraries/` directory and writes `.hex` files into the backend package-data tree at `../src/reacher/hex/<board>/` (committed and shipped in the wheel):

```
src/reacher/hex/mega/
├── fr.hex
├── pr.hex
├── vi.hex
├── omission.hex
└── pavlovian.hex

src/reacher/hex/uno/
├── fr_lite.hex
├── pr_lite.hex
├── vi_lite.hex
└── omission_lite.hex
```

Target boards: `arduino:avr:mega:cpu=atmega2560` (Arduino Mega 2560, ATmega2560) for the five full paradigms, and `arduino:avr:uno` (Arduino UNO, ATmega328P) for the four `_lite` paradigms.

UNO flash use is tight — the lite builds occupy 91-94% of the available 32256 B — so re-check sizes after any firmware change.

---

## Uploading to Arduino

### Via the REACHER frontend

The easiest method. In the REACHER UI:
1. Select a COM port and create a session
2. Choose a paradigm from the dropdown
3. Click "Upload Firmware"

The backend handles the upload via `avrdude` automatically.

### Manually via arduino-cli

```bash
arduino-cli upload -p /dev/ttyUSB0 --fqbn arduino:avr:mega:cpu=atmega2560 --input-file ../src/reacher/hex/mega/fr.hex
```

### Manually via avrdude

```bash
avrdude -p atmega2560 -c wiring -P /dev/ttyUSB0 -b 115200 -U flash:w:../src/reacher/hex/mega/fr.hex:i
```

---

## Data Integrity Measures

| Mechanism | Details |
|---|---|
| Debouncing | SwitchLever: 20 ms, LickCircuit: 20 ms |
| Interrupt-driven frame capture | Microscope frame timestamps captured via rising-edge INT0 ISR on pin 2 |
| Real-time serial logging | All events are sent immediately over serial with session-relative timestamps |
| JSON format | Structured data prevents parsing ambiguity |

---

## Project Structure

```
reacher/firmware/
├── compile.sh                    # Compiles all 5 paradigms -> ../src/reacher/hex/<board>/
├── Doxyfile                      # Doxygen configuration
├── fr/                           # Fixed Ratio paradigm
│   ├── fr.ino
│   └── Config.h
├── pr/                           # Progressive Ratio paradigm
│   ├── pr.ino
│   └── Config.h
├── vi/                           # Variable Interval paradigm
│   ├── vi.ino
│   └── Config.h
├── omission/                     # Omission paradigm
│   ├── omission.ino
│   └── Config.h
├── pavlovian/                    # Classical conditioning paradigm
│   ├── pavlovian.ino
│   ├── PavlovianScheduler.h
│   └── PavlovianScheduler.cpp
├── libraries/
│   └── REACHERDevices/           # Shared device library (v2.4.0)
│       ├── library.properties
│       └── src/
│           ├── Pins.h            # Pin assignments
│           ├── Commands.h        # Serial command codes
│           ├── Device.h/.cpp     # Base class
│           ├── SwitchLever.h/.cpp
│           ├── Cue.h/.cpp
│           ├── Pump.h/.cpp
│           ├── Laser.h/.cpp
│           ├── LickCircuit.h/.cpp
│           ├── Microscope.h/.cpp
│           ├── AuxOutput.h/.cpp  # AUX TTL output (Mega only)
│           ├── AuxControl.h/.cpp # AUX commands, pin checks and chain step shared by fr, vi, pr
│           ├── AuxDraw.h         # AUX seeded draw, no Arduino dependency
│           ├── Scheduler.h/.cpp  # Trigger/chain/action engine
│           ├── Trigger.h
│           ├── Action.h
│           └── ReacherHelpers.h/.cpp
└── docs/                         # Doxygen-generated documentation (git-ignored)

Compiled hex binaries are written to ../src/reacher/hex/<board>/ (committed
package data), not into this directory.
```

---

## API Documentation

Full Doxygen-generated class and function documentation is available in the `docs/` directory. To regenerate:

```bash
doxygen Doxyfile
```

---

## Building the Full REACHER Executable

See the [top-level README](../README.md) for instructions on building the complete standalone REACHER application, which bundles the firmware hex files, frontend, and backend into a single executable.

---

## License

This project is licensed under the MIT License.

## Contact

Joshua Boquiren — [thejoshbq@proton.me](mailto:thejoshbq@proton.me)

[GitHub: Otis-Lab-MUSC/reacher](https://github.com/Otis-Lab-MUSC/reacher) (firmware under `firmware/`)

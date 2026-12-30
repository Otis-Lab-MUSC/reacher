# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

---

## [Unreleased]

## [3.4.0] - 2026-12-30

### Added
- Shock output (AUX) for the Mega `vi` and `pr` sketches: the 14xx AUX commands are offered for
  exactly `fr`, `vi` and `pr` (never a `_lite` board, omission or pavlovian), still only to firmware
  whose IDN advertises `caps: "aux"`, so a board flashed with older `vi` or `pr` firmware gets none.
  The simulator carries AUX for the same three paradigms. Shock in VI/PR was a missed requirement
  for 3.4.0, taken into the release candidate by Josh's exception to the rc rule (feature-complete,
  data format frozen): VI and PR sessions emit the same `SHOCK`, `SHOCK_OMITTED` and
  `SHOCK_SUPPRESSED` events FR already logs. **hex rebuilt, untested on a board**
- Session config advice (warning only, never a refusal) when rewards can land closer together than
  the shock duration: on FR/PR when an armed lever's timeout is shorter than the shock, and on VI
  always, since two intervals' windows can meet

### Changed
- A shock in flight is never extended, in `fr` too: a reward during a pulse makes no draw and logs
  `SHOCK_SUPPRESSED` with `"reason": "pulse_active"`. The simulator mirrors it draw for draw
- `AUX_SET_DURATION`/`AUX_SET_ONSET_DELAY` no longer reset the FR/PR press count mid-session
  (firmware and simulator)
- The firmware refuses `AUX_ARM` with `AUX_UNCONFIGURED` when reward chain 0 has no AUX step, and
  refuses any other pin setter that asks for the AUX pin (`PIN_IN_USE_BY_AUX`)
- `AUX_TEST` is refused while a shock is on (a test pulse or a reward's): the firmware and the
  simulator answer a level-`006` `AUX_PULSE_ACTIVE` line and the pulse keeps its end, where before
  the pulse restarted and the shock ran longer
- `AUX_TEST` is refused during a session, paused included, with a level-`006` `AUX_SESSION_ACTIVE`
  line (firmware and simulator): a test shock reached the animal with no `SHOCK` event in the data
- The shock line rests LOW at least 10 ms between two pulses, counted from when it last went LOW
  (pulse end or forced off). A reward in that gap logs `SHOCK_SUPPRESSED` (`pulse_active`) with no
  draw, and `AUX_TEST` in it is refused with `AUX_PULSE_ACTIVE` (firmware and simulator)
- The firmware clears test-fire at `SESSION_END` instead of at the end of the 200 ms drain, so a
  `TEST_CHAIN` or test-mode press inside the drain no longer shocks
- When the board refuses a pin setter with `PIN_IN_USE_BY_AUX`, the host puts back the pin it showed
  before the send (or stops showing one it never knew) and logs a warning naming the device and the
  refused pin. A saved pin override replayed at connect is still counted as replayed, because the
  replay cannot see the board's answer; that warning is what names the override that did not apply
- CI fails, rather than skips, the native firmware tests when the ArduinoJson source or a host C++
  compiler is missing

### Fixed
- Simulator: pausing a session drops a shock in flight, as `Scheduler::SetPaused` does, so a
  reward after the resume shocks where the board shocks
- Simulator: outside a session a shock pulse is timed on wall time (session time in a session, in
  both realtime and fast modes). Before, the clock stood still between sessions, so after one
  `AUX_TEST` every later test was refused and a second `TEST_CHAIN` was suppressed. The 10 ms rest
  after a pulse cut by `SESSION_START` or `SESSION_END` carries over onto the other clock

### Removed
- The external TTL session-start trigger, end to end: `POST /api/program/{id}/arm-trigger`
  and `/disarm-trigger` (now 404), the `armed` session state, the `EXT_TRIGGER_*` commands
  (1200/1201/1276), `REACHER.arm_external_trigger`/`disarm_external_trigger`/
  `release_external_trigger`, the simulator's `fire_external_trigger`, the `ext_trigger` pin
  component and `PinConstraint.allowed_pins`, and the `trigger_released` field of the serial
  disconnect response. A saved `ext_trigger` pin override is skipped on connect like any
  unknown component. Firmware: `ExternalTrigger` removed from every sketch and the level-`007`
  CONTROLLER `START` event no longer carries `"source"` — **hex rebuilt for the Mega sketches,
  untested on a board**

### Added
- Shock output pin is selectable at runtime: `AUX_SET_PIN (1476)`, payload `{"cmd":1476,"pin":N}`, on the Mega `fr` sketch (default pin 22). The host validates the pin for the Mega only and skips the command on firmware without the `aux` capability
- Level-`006` `AUX_UNCONFIGURED` refusal: arming or test-firing the shock output is refused until its duration (and block N in block mode) is set
- Configurable infusion-counting pumps: `POST /api/program/{id}/limit` takes
  `counted_pumps` (`["PUMP_1"]`, `["PUMP_2"]` or both; `null` = follow the reward pump, the
  default; omitted = keep the current setting; an empty list is a 400 for Infusion/Both).
  `REACHER.set_counted_pumps()` / `get_counted_pumps()` / `get_infusions_by_pump()`; a change
  mid-run applies at once. `GET /api/sessions/{id}` reports `counted_pumps`,
  `follows_reward_pump`, `infusions_by_pump` and `infusion_count`; exported `metadata.json`
  adds `infusions_by_pump` and `counted_pumps`; a new `infusion_count` WebSocket event
  carries the counted total and per-pump split after every counted infusion
- Configurable lever timeout mode: `LEVER_RH_SET_TIMEOUT_MODE (1077)` /
  `LEVER_LH_SET_TIMEOUT_MODE (1377)`, payload key `timeout_mode`, offered for
  `fr`/`pr`/`vi` and their `_lite` twins. `0` = the timeout starts on every ACTIVE
  press (today's behavior, and the default), `1` = only on the press that
  actually triggers the reward. Both codes write one scheduler-wide firmware
  flag — last write wins — exactly as `1074`/`1374` do for the interval
- Backend: `_VALUE_RANGES["timeout_mode"] = (0, 1)` in `routers/hardware.py`, so an
  out-of-range mode is a 400 rather than silently coerced
- Backend: the simulator now models press classification — a press inside an open
  timeout window emits `class: "TIMEOUT"` and does not advance the ratio, as
  firmware does — and echoes `timeout_mode` in a level-`000` CONTROLLER config
  line at session start, which reaches `firmware_information`
- Backend: `pump_target.py` — persists the reward-chain `SET_ACTIVE_PUMP` (221) selection
  per serial port and replays it on connect, mirroring `pin_overrides.py`. Firmware's
  `activePumpTarget` lives only in Arduino RAM and resets to the primary pump on every
  boot, so without this a researcher who selected the secondary pump reverted to the
  primary one on the next connect. New `GET`/`DELETE /api/serial/pump-target` endpoints
  ([#35](https://github.com/Otis-Lab-MUSC/labrynth/issues/35))

### Changed
- Shock output defaults are now duration `0` and block N `0` (unconfigured) in the firmware, UI store and simulator. Arming or test-firing is refused until duration (and N in block mode) is set. **Hex rebuilt for the Mega `fr` sketch** (`bash firmware/compile.sh`)

### Fixed
- An update check that names no channel now follows the running version: a stable build checks the stable channel and is never offered a prerelease; an alpha, beta or rc build checks the prerelease channel
- **Pavlovian sessions never stopped themselves on a board, and lost every trial outcome.**
  `PavlovianScheduler::LogPavlovianEvent` closed its line with `"}` after a numeric timestamp, so
  `TRACE_START`, `REWARD_DELIVERED`, `REWARD_OMITTED` and `ALL_TRIALS_COMPLETE` were not JSON and the host
  dropped them; auto-stop never saw its trigger. **`pavlovian.hex` rebuilt.** New
  `tests/test_pavlovian_firmware_trace.py` runs the real sketch on the host and parses every line it prints;
  the golden-trace build now links sketch-local `.cpp` files, which pavlovian needs
- **Pavlovian Counterbalance (212) did nothing on a board.** The host sent the payload key `enabled`;
  `pavlovian.ino` reads `counterbalance`. `CommandSpec` 212 now sends `counterbalance`, and the simulator
  no longer mirrors the gap
- Block-mode shock draw with N = 0 no longer divides by zero; a 0 ms shock pulse never drives the pin
- **Cue tone and pump relay stuck on after a session ended mid-reward.** Firmware fix in
  `Scheduler::EndSession()`, `Cue` and `Pump`; see `firmware/CHANGELOG.md`. All nine hex files
  rebuilt (`pavlovian` only picks up the shared library change). New
  `tests/test_end_session_outputs.py` compiles each operant sketch for the host against a stub
  Arduino core (`tests/native/`) and fails if an output is still driven after `END`. It needs a
  host `c++` (or `REACHER_HOST_CXX`) and the ArduinoJson source (`ARDUINOJSON_SRC`), and skips
  without them. **Verified on the host build only, not on a board**
- **An Infusion limit on a pump-2 reward chain never fired.** The kernel counted only
  `PUMP`/`PUMP_1` infusions, so after `SET_ACTIVE_PUMP (221)` selected pump 2 the run went
  to its time limit. Infusions now count against the reward pump active when they arrive
  (pump 1 by default and after every port open, pump 2 after 221 = 1)
- Simulator: the manual pump-2 test (413) echoes `PUMP2 test FIRED` like the firmware
  instead of logging a `PUMP` infusion, and reopening the simulated port resets the reward
  chain to pump 1
- Session lifecycle guards: `connect` and `disconnect` return 409 while a run is running
  or paused (connect used to orphan a reader thread; disconnect stranded the run's data);
  `disconnect` leaves the session `disconnected` instead of `idle`; `/start` returns 409
  "Connect the board first" on a closed port instead of 500; `/stop` with nothing running
  returns 200 `{"status": "not_running"}`; `/reset` returns 409 while paused or
  disconnected. A kernel `reconnected` event restores the pre-drop state, and a
  disconnected session with a live run gets the 600 s orphan timeout
- **Stopping or deleting a session whose serial port had closed lost its data.**
  `stop_program()` always sent END, which raised on a closed port before the export ran:
  `/stop` returned 500 and a delete dropped the run unexported. With the port closed it now
  skips the END handshake and its 8 s wait and always exports the buffered data
- **Every deleted session leaked its `monitor_time_limit` thread and about one fd**
  (100 sessions: +100 threads), and `reset()` started new threads without joining the old
  ones. New `REACHER.shutdown()` stops and joins the kernel threads under one 20 s
  deadline (skipping dead threads and the caller's own thread) and closes and drops the
  session logger; `destroy_session` calls it outside the manager lock
- **An Infusion or Both limit set without a `delay` never stopped the run.** The kernel
  left `stop_delay` as `None`, so every limit check raised a `TypeError` in the monitor
  thread. The delay now defaults to 0 (stop as soon as the limit is met), and a limit that
  is only half configured never raises. `reset()` keeps the configured limits, and the
  infusion limit counts the whole session, so `/split` no longer restarts it from 0
- `uv.lock` was missing `openpyxl` (added with the Excel export in #82), so
  `uv run --frozen` failed at test collection; the lock is refreshed
- `firmware/compile.sh` now checks for the ArduinoJson library, which is not
  vendored in `firmware/libraries/` and was undocumented; 7.4.3 reproduces the
  committed hex byte-for-byte
- **Variable Interval delivered no rewards at all.** `vi`/`vi_lite` zeroed the
  Trigger's live availability window (`windowStart`/`windowEnd`/`firedInWindow`)
  from `configureVariableInterval()` in `Config.h`. Because `vi.ino`'s
  `StartSession()` runs `ReconfigureChain()` *after* `scheduler.StartSession()`
  seeds the window, the config helper won — and `Trigger::OnTick()` gates its
  re-arm on `windowEnd > 0`, so a zeroed `windowEnd` was unrecoverable. The VI
  trigger went permanently dead and no VI session ever fired a reward chain.
  `SET_VI_INTERVAL (204)` hit the same path mid-session. Present in every
  release from v3.0.1 (regressed in the session-start filter-shadow reset) to
  v3.4.0-beta.3

### Notes
- **Re-run any VI data collected on v3.0.1 through v3.4.0-beta.3.** Those
  sessions recorded lever presses normally but delivered zero reinforcement, so
  they are extinction data regardless of what the protocol specified. The press
  counters looked plausible at default settings (`timeout_mode=0`,
  `timeout=20000`), which is how it went unnoticed: the lever timeout still
  throttled presses into a believable ACTIVE/TIMEOUT split. With
  `timeout_mode=1` or a zero timeout the giveaway was visible — the timeout
  never armed, so *every* press logged `ACTIVE_PRESS`
- Worth knowing if you have FR2+ or PR/VI data already collected with a non-zero
  timeout: in mode `0` (which is what every existing rig has been running) a
  `TIMEOUT`-classified press is logged but never counted toward the ratio, so the
  animal had to space **every** press by at least the timeout interval to earn
  anything — not just the presses after a reward. In VI the same mechanism can
  cost a reward outright, because an ACTIVE press landing just before an
  availability window locks the lever for the whole window. FR ships
  `timeout = 0` and is unaffected at defaults; PR and VI ship `20000`. Mode `1`
  is the opt-in fix; nothing changes for anyone who does not set it
- No hardware verification was possible — every behavioral claim above comes from
  reading the firmware and from the host-side simulator, not from a rig

### Known issues
- The shock output (AUX) works on the Arduino Mega with the `fr` sketch only
- A Pavlovian session started with no cues armed ends on the firmware's first tick. Since 3.4.0-beta.10 Stop returns at once in that case; earlier backends waited about 10 s and logged "export may be incomplete"

---

## [3.3.0] - 2026-07-27

_fr_lite is now a first-class paradigm: the UNO firmware picker filters to lite-only
sketches, and the backend command-dispatch gate no longer 400s on fr_lite sessions._

### Added
- Backend: `commands.py` — `fr_lite` added to `PARADIGMS`/`ALL_PARADIGMS`. Microscope
  and SLM commands explicitly exclude it (no two-photon hardware on lite boards);
  ~20 general FR-paradigm commands (ratio, lever timeout, cue/pump onset-delay +
  lever-filter, all laser commands) explicitly include it
  ([#53](https://github.com/Otis-Lab-MUSC/reacher/issues/53))
- Backend: `simulator.py` gains fr_lite support (schedule mapping + sketch reporting)
  so the fix below is testable without hardware

### Fixed
- Backend: `kernel/commands.py` carried its own `PARADIGMS` tuple that was missing
  `"fr_lite"`, so the command-dispatch gate at `hardware.py:73` rejected nearly every
  command for a fr_lite session with a 400 — fr_lite sessions were non-functional
  end-to-end despite the firmware shipping in v3.2.0
  ([#53](https://github.com/Otis-Lab-MUSC/reacher/issues/53))
- Backend: `uploader.py`'s `list_available()` now declaratively filters UNO to only
  `_lite`-suffixed paradigms, instead of relying on legacy full-size hex files being
  absent from `hex/uno/` — the UNO firmware picker no longer offers paradigm sketches
  the board can't run
- Backend: `reacher.py`'s `get_detected_paradigm()` now distinguishes a lite-flashed
  board from a full-size one on reconnect via the firmware `"sketch"` field, since
  both report the same `"FIXED_RATIO"` schedule

---

## [3.2.0] - 2026-07-24

### Added
- Firmware: `firmware/fr_lite/` — a new Fixed Ratio sketch targeting Arduino UNO
  (ATmega328P, 32KB flash / 2KB RAM). Drops Microscope + SLM two-photon sync (neither
  fits the UNO's budget); every other shareable device (levers, cue/cue2, pump/pump2,
  lick circuit, laser) and command code is unchanged from `fr.ino`. `ds.microscope` is
  now null-guarded in `ReacherHelpers.cpp` (mirroring the existing `ds.laser` pattern)
  so the lite sketch can pass `nullptr` safely. `compile.sh` builds `fr_lite` for `uno`
  → `src/reacher/hex/uno/fr_lite.hex`, alongside the existing legacy `uno/*.hex`
  artifacts; `uploader.py`'s `PARADIGMS` gains `fr_lite` as a `board=uno` upload target.
  Compiles at 94% flash / 62% RAM on `arduino:avr:uno`
  ([#51](https://github.com/Otis-Lab-MUSC/reacher/issues/51))

### Fixed
- Firmware: `fr/Config.h`'s `DEFAULT_CUE_FREQUENCY`/`DURATION`, `DEFAULT_PUMP_DURATION`,
  `DEFAULT_LASER_FREQUENCY`/`DURATION`, and `DEFAULT_TIMEOUT_INTERVAL` still held their
  old non-zero values from before the per-device onset-delay refactor, so a
  freshly-flashed board fired real cue/pump/laser output the moment a device was armed,
  before any experimenter configuration. All six are now zero, so the board ships inert
  until explicitly configured. `firmware/README.md`'s FR section is also rewritten — it
  still described the old cue-offset-relative "trace interval" chaining model, no longer
  present in code, instead of the current per-device onset-delay model
  ([#49](https://github.com/Otis-Lab-MUSC/reacher/issues/49))
- Firmware: `Laser::UpdateHalfCycle()` divided by `frequency` unguarded; zeroing
  `DEFAULT_LASER_FREQUENCY` (above) meant a fresh board's laser hit a `1.0f / 0`
  division whose result was then cast to `uint32_t` — undefined behavior — the moment
  `LASER_TEST` fired or a reward chain activated an unconfigured laser. Now guarded:
  frequency `0` keeps the laser off instead of computing a half-cycle
- Firmware: `MICROSCOPE_ARM`/`DISARM`/`TEST`/`SET_TRIG_PIN` silently reported success
  on boards without a microscope (e.g. `fr_lite` on UNO) instead of erroring. Now
  falls through to the sketch's "Command not found" response, matching how `SLM_*`
  commands (absent from the shared handler) already behave

---

## [3.1.1] - 2026-07-22

_SLM SYNC never captured a timestamp on the Mega 2560: the pin-change interrupt was armed on the wrong port bit._

### Fixed
- Firmware: `Slm` derived its PCINT registers with hand-rolled `timestampPin - 8`
  arithmetic, which is only valid on the ATmega328 (UNO), where PORTB is PB0–PB5 ==
  pins 8–13. On the Mega 2560 PORTB is PB4–PB7 == pins 10–13, so the default pin 11
  armed `PCMSK0` bit 3 — physical pin 50 — and the ISR polled that same wrong bit.
  No edge on the actual SLM input was ever observed, so `HandleTimestampSignal()`
  never emitted a level-`009` event and the SLM timestamp stream was silently empty.
  The register/bit/mask are now derived from the Arduino core macros
  (`digitalPinToPort` / `portInputRegister` / `digitalPinToBitMask` /
  `digitalPinToPCMSKbit`), mirroring how `Microscope` uses `digitalPinToInterrupt`
  to stay board-portable ([#47](https://github.com/Otis-Lab-MUSC/reacher/issues/47))
- Firmware: `Slm::SetPin` now rejects any pin outside the PCINT0 group with a
  level-`006` `pin_not_pcint0` error and keeps the current pin. Previously each
  sketch pre-clamped the request with `constrain(pin, 10, 13)`, which made the guard
  unreachable and silently mapped an out-of-group request onto a different valid pin
  — a request for pin 8 became pin 10 (the right-hand lever) and was reported back as
  success ([#47](https://github.com/Otis-Lab-MUSC/reacher/issues/47))
- Firmware: `Slm`'s ISR-shared `pinInputReg` and `pinBitMask` are now correctly
  `volatile`-qualified. They are written from `SetPin()` in main context and read
  inside `PCINT0_vect`, and this core builds with `-flto`, so the missing qualifiers
  were a live miscompilation risk. `ISR(PCINT0_vect)` also null-guards the singleton,
  matching `Microscope::TimestampISR`
- Backend: `MEGA_PCINT0` narrowed from `8–13` to `{10, 11, 12, 13}` — the Mega's
  non-SPI PORTB pins. Pins 8/9 are PORTH on that part and cannot raise `PCINT0_vect`
  at all, so the old range advertised two pins the firmware could never capture on
  ([#47](https://github.com/Otis-Lab-MUSC/reacher/issues/47))
- Backend: `board_sets()` now falls back to `MEGA_PCINT0` rather than `UNO_PCINT0`
  when the board is unknown. It remains UNO-first for the digital/PWM/interrupt sets
  (those are the narrower, safer default), but the PCINT0 relation is inverted —
  `UNO_PCINT0` is the *wider* set, and board detection legitimately returns `None`
  for clone/unrecognized USB IDs on real Mega hardware. `MEGA_PCINT0` is a subset of
  `UNO_PCINT0`, so it is the only choice valid on both boards
- Docs: the `SLM_SET_PIN` comment in `Commands.h`, the mirrored comment in
  `kernel/commands.py`, and the user-facing `CommandSpec` description all said
  "Arduino pins 8–13". The description in particular told operators 8/9 were legal
  when `validate_pin` now rejects them on a Mega. All three now state the board split:
  PCINT0/PORTB group — 10–13 on the Mega, 8–13 on the UNO

---

## [3.1.0] - 2026-07-17

### Fixed
- Firmware: PUMP and LASER onset timing in fr/pr/vi/omission was hardcoded relative to
  when CUE finished, not the lever press itself; each output device (CUE, PUMP, LASER)
  now fires at press onset + its own independent per-device delay only, with no
  dependency on another device's onset or duration. Fixes a pre-existing inconsistency
  where `vi.ino` only applied the laser onset delay in RH-only mode and `omission.ino`
  never applied it at all. Pavlovian's own scheduler/timing model is untouched
  ([#45](https://github.com/Otis-Lab-MUSC/reacher/issues/45))
- `_VALUE_RANGES["delay"]` validation bound was `(0, 60000)`, ten times too low versus
  firmware's actual `(0, 600000)` clamp and all three devices' frontend maximums
- Command 673 (`LASER_SET_ONSET_DELAY`) incorrectly excluded `pavlovian` from its
  paradigm list even though Pavlovian already sends it
- `omission.ino`/`vi.ino` still clamped incoming onset-delay values to 60000ms while
  the backend now accepts up to 600000ms (matching fr/pr/pavlovian's firmware clamp) —
  values above 60000ms would silently truncate on those two paradigms with no error
  reported back, caught during the v3.1.0 pre-release audit
- Removed an orphaned session-config validation rule that still checked a
  `paradigmSettings.traceInterval` field against the session time limit; the field
  (and the reward-chain semantics it validated) no longer exist after the
  `TRACE_INTERVAL` removal above, so the rule was dead code

### Removed
- `TRACE_INTERVAL` global and the `SET_TRACE_INTERVAL` command (220) from fr/pr/vi —
  superseded by per-device onset delays; any resulting cue-to-reward gap is now
  inferred and labeled in the Labrynth timeline rather than stored as a separate
  parameter (operant paradigms only; Pavlovian's own `PAV_TRACE_INTERVAL` is untouched)

### Added
- SLM SYNC: `SLM_SET_LASER_FREQUENCY` (1102) and `SLM_SET_LASER_DURATION` (1103)
  commands and inert storage fields on the `Slm` class, wired into all five sketches,
  so a session record captures what the laser's frequency/duration should have been —
  for post-hoc reconciliation, not tied to real laser control
  ([#45](https://github.com/Otis-Lab-MUSC/reacher/issues/45))

---

## [3.0.2] - 2026-06-26

### Fixed
- Firmware: lever source filter shadows (`CUE_SOURCE_FILTER`, `CUE2_SOURCE_FILTER`,
  `PUMP_SOURCE_FILTER`, `PUMP2_SOURCE_FILTER`) were unconditionally reset to `NONE`
  in `StartSession()`, silently discarding any per-device filter configuration sent
  via cmds 378/388/478/488 before session start and making the Lever Filter UI
  controls non-functional end-to-end across FR, PR, VI, and Omission paradigms;
  filters now survive `StartSession()` and are correctly baked into the reward chain
  by the subsequent `ReconfigureChain()` call ([#43](https://github.com/Otis-Lab-MUSC/reacher/issues/43))

---

## [3.0.1] - 2026-06-25

### Fixed
- `REACHER_HOST` now defaults to `127.0.0.1` (loopback); set to `0.0.0.0` to accept LAN connections. Prevents unintended exposure of unauthenticated endpoints on multi-host networks ([#37](https://github.com/Otis-Lab-MUSC/reacher/issues/37))
- `GET /api/firmware/diagnostics` leaked filesystem paths and a directory listing to unauthenticated callers; endpoint now requires the Bearer token ([#38](https://github.com/Otis-Lab-MUSC/reacher/issues/38))
- Lifecycle shutdown beacon now refuses to terminate the process while a session is in the `uploading` state, closing a mid-acquisition termination window alongside the existing `running`/`paused` guards ([#39](https://github.com/Otis-Lab-MUSC/reacher/issues/39))
- Microscope frame-drop counter (`FW-003`) was silently reset at every `ReconfigureChain()` call and never surfaced to the backend; counter now persists across reconfigurations and is emitted in status frames ([#40](https://github.com/Otis-Lab-MUSC/reacher/issues/40))
- Kernel log-write failures (disk full, permission denied) were swallowed silently; failures now surface as throttled WebSocket warnings so the operator is notified in real time ([#41](https://github.com/Otis-Lab-MUSC/reacher/issues/41))
- Lever source filter shadows were not reset at session start, causing stale filter state from the previous session to bleed into the next; CUE2 filter chain step added to FR/PR/VI/Omission schedules ([#42](https://github.com/Otis-Lab-MUSC/reacher/issues/42))

---

## [3.0.0] - 2026-06-24

_reacher v3.0.0 stable — first stable and first PyPI release of the v3 line. See each
beta section below for the full incremental change history._

### Added
- **Firmware source folded into this repo** at `firmware/` (sketches, `libraries/REACHERDevices/`, `compile.sh`) — imported from the archived `Otis-Lab-MUSC/reacher-firmware`; hex committed as package data at `src/reacher/hex/<board>/`
- Session config validation endpoint (`POST /api/validate/config`): 43-rule deterministic engine covering paradigm required fields, hardware device checks, session limit conflicts, temporal ordering, and Pavlovian-specific rules; structured warnings with severity levels surfaced in Labrynth's Start Modal
- Per-device onset-delay commands: `CUE_SET_ONSET_DELAY` (377/387), `PUMP_SET_ONSET_DELAY` (477/487)
- Per-device lever-routing commands: `CUE_SET_LEVER_FILTER` (378/388), `PUMP_SET_LEVER_FILTER` (478/488), `LASER_TRIGGER_LH_ONLY` (685)
- `GET /api/serial/ports` now includes a `portBoards` map (VID/PID auto-detect) so Labrynth can pre-fill the firmware upload board selector
- Temporal validation rules 37–40: warn when lever timeout is shorter than a contingent cue's onset delay + duration
- Multi-machine validation test suite for remote/proxy session control
- `pavlovian.ino` CS+/CS− pulse handlers (374/375/384/385)

### Changed
- Config validator is now a pure-Python rule engine — Ollama/LLM backend and `REACHER_OLLAMA_URL`/`REACHER_OLLAMA_MODEL` env vars removed
- Firmware version coupled to package version: `bump-version.py` stamps `library.properties` and each sketch's `SendIdentification()`; recompile hex after every bump
- FR/PR laser routing uses configurable `LASER_LEVER_FILTER` (RH or LH) instead of hardcoded RH; onset-delay clamp raised to 600 000 ms
- Pavlovian `counterbalance` (212), `consumption_window` (215), and `pulse_config` (219) params re-enabled in the command registry
- Default upload board changed from UNO to Mega 2560
- Rebranded umbrella project from "REACHER Suite" to "Phoxel Workbench" across documentation; package name, APIs, and serial protocol unchanged

### Fixed
- Infusion-limit counter increments for operant paradigms (`PUMP_1`) alongside legacy `PUMP` ([#3.0.0-beta.3](https://github.com/Otis-Lab-MUSC/reacher/issues/))
- Proxy WebSocket endpoint replays `session_state` on connect — late-connecting relays no longer stay stuck at `idle`
- Armed cue/secondaryCue with `frequency: 0` is now a pre-flight hard error (blocked before start)
- In-app update download: Linux asset suffix patterns and `follow_redirects=True` fixed

---

## [3.0.0-beta.7] - 2026-06-18

### Added
- `pavlovian.ino` now implements the CS+/CS- cue pulse command handlers (`CUE_SET_PULSE_ON`/`OFF` and `CUE2_SET_PULSE_ON`/`OFF` — codes 374/375/384/385) that the Pavlovian UI emits, reusing `Cue::SetPulsed` with per-cue/per-direction shadow globals. These codes were declared in the `CommandCode` enum + labrynth metadata but parsed by no sketch, so preset-driven Pavlovian sessions returned a `006` "command not found". `KNOWN_BACKEND_ONLY` is now empty, so `test_command_parity` enforces firmware coverage of every command code ([#24](https://github.com/Otis-Lab-MUSC/reacher/issues/24))

### Fixed
- An armed primary/secondary cue with `frequency: 0` is now a hard pre-flight validation **error** instead of an acknowledgeable warning, mirroring the existing armed-laser-frequency-0 rule. The config is blocked before session start rather than surfacing a raw HTTP 400 ("frequency must be between 1 and 65535") when the frequency command is emitted; the `hardware.py` per-command range check is left unchanged (defense-in-depth) ([#25](https://github.com/Otis-Lab-MUSC/reacher/issues/25))

---

## [3.0.0-beta.6] - 2026-06-18

### Added
- `LASER_TRIGGER_LH_ONLY` (685) — fire the isolated laser on LH-lever presses; mirrored into the Python `CommandCode` enum + registry ([#67](https://github.com/Otis-Lab-MUSC/labrynth/issues/67))

### Changed
- FR/PR laser routing now uses a configurable `LASER_LEVER_FILTER` (RH or LH) instead of a hardcoded RH source; `LASER_SET_ONSET_DELAY` (673) reconfigures the chain unconditionally so the onset applies in contingent mode too; onset-delay clamp raised to 600000 ms to match cue/pump ([#67](https://github.com/Otis-Lab-MUSC/labrynth/issues/67))
- Pavlovian scheduler honors the laser onset delay at the REWARD and CUE activation sites, clamped to the active phase window so onset can't bleed into a later phase/trial ([#69](https://github.com/Otis-Lab-MUSC/labrynth/issues/69))

### Fixed
- `pavlovian.ino` now handles `LASER_SET_ONSET_DELAY` (673) instead of returning a `006` "command not found" ([#69](https://github.com/Otis-Lab-MUSC/labrynth/issues/69))

---

## [3.0.0-beta.5] - 2026-06-17

### Fixed
- Re-enabled the Pavlovian `counterbalance` (212), `consumption_window` (215), and `pulse_config` (219) command params in the registry — they had been incorrectly marked deprecated, which hid them from Labrynth's Pavlovian panel. They are now live and carry their documented payload contract ([#21](https://github.com/Otis-Lab-MUSC/reacher/issues/21))

### Changed
- Rebranded the umbrella project from "REACHER Suite" to "Phoxel Workbench" across documentation. The package name, import name, APIs, and serial protocol are unchanged ([#19](https://github.com/Otis-Lab-MUSC/reacher/issues/19))

### Added
- Multi-machine validation test suite exercising remote/proxy session control across paired hosts ([#15](https://github.com/Otis-Lab-MUSC/reacher/issues/15), [labrynth#16](https://github.com/Otis-Lab-MUSC/labrynth/issues/16))

---

## [3.0.0-beta.4] - 2026-06-16

### Fixed
- Proxy/IoT-mode remote sessions no longer receive zero behavioral events. The WebSocket endpoint now replays the current `session_state` to each client immediately on connect, so a late-connecting proxy relay (or any reconnect) learns a running session instead of staying stuck at the browser's default `idle` — previously the Pi broadcast its `idle → connected → running` transitions to an empty client set before the relay connected, and the frontend silently dropped every event ([labrynth#15](https://github.com/Otis-Lab-MUSC/labrynth/issues/15))
- WebSocket relay upstream connection now disables the library-level ping (`ping_interval=None`), relying on uvicorn's server-side keepalive to avoid a second ping layer racing it into a silent teardown under load

---

## [3.0.0-beta.3] - 2026-06-15

### Fixed
- Infusion-limit counter (`_infusion_count`) now increments for operant-paradigm sessions (FR/PR/VI/Omission); the counter checked only for `device == "PUMP"` but operant firmware emits `device: "PUMP_1"`, so `check_limit_met()` was permanently unsatisfied for these paradigms ([labrynth#45](https://github.com/Otis-Lab-MUSC/labrynth/issues/45))

---

## [3.0.0-alpha.1] - 2026-06-12

_First release of the **v3** line and the first public release since `v1.1.1`.
The v2 series lived only on the `develop` branch (tagged `*-dev`) and was never
published as a stable release; this alpha consolidates all of that work into the
new `main`-based release flow. Pre-stable, intended for lab/internal testing._

### Added
- Version bumped to **3.0.0-alpha.1**, the first cut of the v3 major line under the new semver prerelease policy (`alpha → beta → rc → stable`).
- **Firmware source folded into this repo** at `firmware/` (sketches, `libraries/REACHERDevices/`, `compile.sh`, Doxyfile) — imported from the now-archived `Otis-Lab-MUSC/reacher-firmware` at `5c63fa7`. `firmware/compile.sh` writes hex into the committed package-data tree `src/reacher/hex/<board>/`
- `tests/test_command_parity.py` — parses `firmware/libraries/REACHERDevices/src/Commands.h` and asserts parity with the `CommandCode` enum (skips when firmware source is absent, e.g. installed-wheel runs); `KNOWN_BACKEND_ONLY` whitelists the `CUE_SET_PULSE_*` codes (374/375/384/385) that the Pavlovian UI sends but no sketch parses yet
- `GET /api/serial/ports` now includes a `portBoards` map (`{device: board_id | null}`) alongside the `ports` list; uses `detect_board_from_port()` USB VID/PID lookup so Labrynth can auto-fill the firmware upload board selector without a separate API call
- Validation rules 37–40 in `_check_temporal()`: warn when a lever's `timeout` is shorter than a contingent cue's onset delay + duration; when `timeout == 0` the warning is unconditional — back-to-back presses are guaranteed to overlap cue playback

### Changed
- Firmware version is now coupled to the package version: `scripts/bump-version.py` also stamps `firmware/libraries/REACHERDevices/library.properties` and each sketch's `SendIdentification()` string (recompile hex after a bump). Fixed the prior sketch-vs-library version mismatch — all firmware version strings now track the package version (this release: `v3.0.0-alpha.1`)
- Firmware uploader hex resolution: dropped the stale monorepo cwd candidates (`labrynth/firmware/hex`, `reacher-firmware/hex`); the GitHub recovery fetch now targets `Otis-Lab-MUSC/reacher` (`src/reacher/hex`) since `reacher-firmware` was archived. Package data remains the canonical source

---

## [2.3.2-dev] - 2026-06-09

### Added
- `CUE_SET_LEVER_FILTER (378)`, `CUE2_SET_LEVER_FILTER (388)`, `PUMP_SET_LEVER_FILTER (478)`, `PUMP2_SET_LEVER_FILTER (488)` registered in `CommandCode` and `COMMAND_REGISTRY` with `payload_key="filter"`, `payload_type="int"`, paradigm filter `["fr", "pr", "vi", "omission"]`; supports the new per-device lever routing UI in Labrynth
- Laser `delay` parameter (command 673) added to `_VALUE_RANGES` validation; laser `rh_lever` mode (684) added to `_COMMAND_STATE_MAP`
- Session config validation endpoint (`POST /api/validate/config`): validates the assembled session config against 43 deterministic rules before `start_program()` fires; returns structured warnings (`field`, `message`, `severity`) grouped into five rule categories — paradigm required fields, hardware device checks, session limit conflicts, temporal ordering constraints, and Pavlovian-specific rules; degrades gracefully to empty warnings on any internal error so session start is never blocked
- `validators.py` — pure-Python rule engine; rules cover all five paradigms (FR, PR, VI, Omission, Pavlovian), pump/cue/laser duration-zero detection, temporal ordering (trace interval and lever timeout vs session time limit with ms↔s unit conversion), Pavlovian CS-tone frequency identity, trial count firmware limit (128) enforcement, cue + trace interval vs ITI-min overlap, and cue pulse misconfiguration
- `CUE_SET_ONSET_DELAY (377)`, `CUE2_SET_ONSET_DELAY (387)`, `PUMP_SET_ONSET_DELAY (477)`, `PUMP2_SET_ONSET_DELAY (487)` registered in `CommandCode` and `COMMAND_REGISTRY` with `payload_key="delay"`, `payload_type="int"`, paradigm filter `["fr", "pr", "vi", "omission"]`; supports per-device onset delay UI in Labrynth

### Changed
- Validation is now a synchronous, deterministic rule engine — the Ollama/LLM backend and its `REACHER_OLLAMA_URL` / `REACHER_OLLAMA_MODEL` env vars have been removed; `httpx` is no longer a validation dependency
- `DEFAULT_BOARD` in `uploader/boards.py` changed from `"uno"` to `"mega"`; UNO board profile retained for backward-compatible session playback but is no longer the default for new sessions or unrecognized hardware

### Fixed
- In-app update download: Linux asset suffix patterns corrected to match CI-produced filenames (`_amd64.deb`, `-linux-x64.tar.gz`, `-linux-x64.AppImage`) — previous patterns (`-linux-amd64.*`) never matched any release asset, causing "No download link available for this platform" on all Linux installs
- In-app update download: `follow_redirects=True` added to the `httpx` streaming call in `_do_download` — GitHub `browser_download_url` returns a 302 to the CDN; without this the download failed immediately with `302: Failed to download asset`
- CORS `allow_methods` now includes `PUT` (hardware pin-assignment endpoint was missing this method for browser clients)

---

## [2.3.1-dev] - 2026-06-02

### Added
- SLM (Spatial Light Modulator) timestamp device support: new serial event level `009` (`{"level":"009","device":"SLM","timestamp":<ms>}`) emitted by firmware on PCINT0 rising edge; backend stores timestamps in `slm_data` list and exports `slm_timestamps.csv` in session ZIP when data is present
- `GET /api/data/{session_id}/slm` endpoint returning collected SLM timestamps and count
- PCINT0 pin-group constraint in `pin_overrides.py` (`requires_pcint: bool`); SLM pin validated against pins 8–13 on both UNO and Mega; `UNO_PCINT0` / `MEGA_PCINT0` frozensets added
- Command codes `SLM_DISARM=1100`, `SLM_ARM=1101`, `SLM_SET_PIN=1176` registered in `CommandCode` and `COMMAND_REGISTRY`
- `metadata.json` in export ZIP now includes `slm_event_count`
- `_COMMAND_STATE_MAP` entries for SLM arm/disarm/pin state tracking

---

## [2.0.2] - 2026-05-29

### Fixed
- CONTROLLER END event now reliably lands in `behavior_data` before export — `stop_program()` waits for the firmware's END acknowledgement (up to 8s) rather than a fixed 2s sleep, preventing the final session event from being silently dropped
- `program_running` guard relaxed for CONTROLLER device events so START/END markers are always persisted regardless of stop-sequence timing

---

## [2.0.1] - 2026-04-07

### Added
- `reacher-monitor` terminal dashboard (Rich) showing pairing code, health, and session state; bouncing ASCII animation while session is running
- mDNS service advertisement (`_reacher._tcp.local.`) via `zeroconf` for zero-config peer discovery
- Pairing system with rotating 6-digit codes and `/api/pairing/claim` endpoint; paired-peer store at `~/.reacher/machines.json`
- Transparent HTTP and WebSocket proxy router (`/api/proxy/{device_id}/...`) so the browser never holds remote API keys
- Per-port Arduino pin override system (`~/.reacher/pin_overrides.json`) with `*_SET_PIN` command replay on reconnect
- Board profile registry (`boards.py`) supporting Arduino UNO and Mega 2560
- `systemd/reacher@.service` and `systemd/reacher-monitor@.service` unit files for Linux host deployment; `TERM=linux` fix for bare-tty monitor
- Bearer-token authentication on all `/api/*` routes; auto-generated key at `~/.reacher/api_key`; WebSocket uses `?token=<key>`
- Session segmentation via SPLIT and RESTART commands
- `GET /browse` endpoint for native folder picker dialog (zenity on Linux, tkinter fallback)
- Firmware readiness gate: kernel holds command execution until firmware IDN handshake completes
- Mega 2560 hex files added alongside UNO artifacts
- PyPI publishing workflow and `scripts/install.sh` for Raspberry Pi hosts

### Changed
- File export default destination aligned to `~/Downloads`; persisted fallback destination removed
- Idle-timer and shutdown-timer configuration added to watchdog

### Fixed
- Watchdog no longer triggers shutdown before serial connection is established
- Controller log file handle kept open with batched fsync (Bug 4.9)
- Event callback failures counted and exposed on session endpoint (Bug 7.4)
- Throttled WebSocket warning emitted on serial queue overflow (Bug 2.6)
- Resilient wrapper added for kernel daemon threads to survive transient exceptions (Bug 7.1)
- Proxy websocket relay now connects upstream before accepting browser connection
- `PUT` and `PATCH` methods added to proxy route
- avrdude DLL dependencies bundled; `-C` flag passed in frozen mode; errors surfaced on firmware endpoint
- Lifecycle shutdown endpoint made auth-free for `sendBeacon` on tab close
- uvicorn `dictConfig` disabled in frozen (PyInstaller) mode to prevent crash
- Frame events gated on `program_flag` to prevent post-stop data capture
- ZIP export now includes all segment CSVs and event log
- Export archive suffix stripped from session filename
- `409` returned for hardware commands on idle or unconnected sessions
- Pavlovian laser state (691–695) tracked in command state map
- Paradigm and deprecation checks enforced on command dispatch
- `trial_type` passed through for Pavlovian `TRIAL_START` events
- Microscope frame CSV skipped when no data was captured (avoids empty file in export)

---

## [2.0.0] - 2026-02-23

_Changelog tracking started at this version. Earlier history not recorded._

### Added
- FastAPI backend with REST + WebSocket server on port 6229
- Multi-threaded serial communication kernel (`REACHER` class) with three daemon threads: `serial_thread`, `queue_thread`, `time_check_thread`
- `SessionManager` coordinating multiple simultaneous sessions with port locking
- `FirmwareUploader` wrapping `avrdude` for flashing `.hex` files to Arduino
- 71-entry `COMMAND_REGISTRY` with paradigm filtering (FR, PR, VI, Omission, Pavlovian)
- 12 REST routers: sessions, serial, firmware, hardware, program, data, file, websocket, discovery, pairing, proxy, lifecycle
- WebSocket real-time event streaming per session
- Newline-delimited JSON serial protocol at 115200 baud; `*IDN?` handshake; event level codes `000/001/006/007/008`

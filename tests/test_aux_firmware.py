"""The AUX (shock) output of the Mega operant sketches, run as real firmware on the host.

Each sketch that carries AUX (fr, vi, pr) is compiled against
``tests/native/arduino_stub`` and driven by ``tests/native/aux_harness.cpp``,
which records every run of ticks the AUX pin was HIGH, the shape of reward
chain 0 after each command, and the serial lines. One tick is one millisecond.

Needs a host C++ compiler and the ArduinoJson source, like
test_end_session_outputs.py; skips loudly without them.
"""

import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from tests.test_end_session_outputs import FIRMWARE, LIB_SRC, MEGA, NATIVE, STUB, _arduinojson, _cxx

HARNESS = NATIVE / "aux_harness.cpp"

#: The sketches that carry the AUX output. omission, pavlovian and every _lite never do.
AUX_SKETCHES = ("fr", "vi", "pr")

#: SwitchLever registers an edge once the pin has been stable for more than its 20 ms debounce.
DEBOUNCE_MS = 21

PIN_AUX = 22
AUX_TYPE = 10  # DeviceType::AUX in Device.h, as E_PENDING_FULL reports it

GOLDEN_BLOCK_K2_N5 = "S..S.SS...S.S...S.S."

#: VI interval for the reward-on-demand setup. Trigger::OnTick re-places the window
#: at each interval boundary, at a random start inside it, and a press is judged
#: before OnTick runs, so only a press on an interval's last tick is sure to land
#: in the window, whatever the draw. With 2 ms intervals that is every other tick.
VI_PERIOD_MS = 2

#: Commands that make a press a reward, per sketch: no lever timeout, and FR1,
#: PR1 without a step, or VI with 2 ms intervals (Script.press picks the tick).
EVERY_PRESS_REWARDS = {
    "fr": [{"cmd": 1074, "timeout": 0}, {"cmd": 201, "ratio": 1}],
    "pr": [{"cmd": 1074, "timeout": 0}, {"cmd": 201, "ratio": 1}, {"cmd": 205, "step": 0}],
    "vi": [{"cmd": 1074, "timeout": 0}, {"cmd": 204, "interval": VI_PERIOD_MS}],
}

pytestmark = [
    pytest.mark.skipif(not (LIB_SRC / "Scheduler.cpp").is_file(), reason="firmware source not present"),
    pytest.mark.skipif(_cxx() is None, reason="no host c++ compiler: set REACHER_HOST_CXX"),
    pytest.mark.skipif(_arduinojson() is None, reason="ArduinoJson source not found: set ARDUINOJSON_SRC"),
]


@dataclass
class Result:
    """What one harness run produced."""

    events: list[dict]
    chains: list[dict]
    appends: list[dict]
    high: list[tuple[int, int, int]]  # (pin, first HIGH tick, first LOW tick)

    def aux_outcomes(self) -> list[dict]:
        return [e for e in self.events if e.get("level") == "007" and e.get("device") == "AUX_1"]

    def runs(self, pin: int = PIN_AUX) -> list[tuple[int, int]]:
        return [(start, end) for p, start, end in self.high if p == pin]

    def high_at(self, tick: int, pin: int = PIN_AUX) -> bool:
        return any(start <= tick < end for start, end in self.runs(pin))


@dataclass
class Script:
    """A harness script. Times are loop() ticks after setup()."""

    sketch: str
    cmds: list[tuple[int, dict]] = field(default_factory=list)
    presses: list[tuple[int, int]] = field(default_factory=list)
    extra: list[str] = field(default_factory=list)
    end: int = 0
    next_tick: int = 1
    #: Set for VI sessions from EVERY_PRESS_REWARDS: presses land on an interval's last tick.
    window_period: int = 0

    def send(self, *commands: dict, at: int | None = None) -> int:
        """Queue commands one tick apart from ``at`` (default: the next free tick); return the last tick."""
        tick = self.next_tick if at is None else at
        for c in commands:
            self.cmds.append((tick, c))
            tick += 1
        self.next_tick = max(self.next_tick, tick)
        return tick - 1

    def press(self, at: int, ms: int = 30) -> int:
        """The RH lever goes down at ``at`` (or a tick later on VI); returns the tick the press registers."""
        if self.window_period:
            since_start = at + DEBOUNCE_MS - session_start(self)
            at += (self.window_period - 1 - since_start) % self.window_period
        self.presses.append((at, ms))
        return at + DEBOUNCE_MS

    def text(self) -> str:
        lines = [f"cmd {t} {json.dumps(c)}" for t, c in self.cmds]
        lines += [f"press {t} {ms}" for t, ms in self.presses]
        lines += self.extra
        lines.append(f"end {self.end}")
        return "\n".join(lines) + "\n"


@pytest.fixture(scope="module")
def build(tmp_path_factory):
    out_dir = tmp_path_factory.mktemp("aux_firmware")
    built: dict[str, Path] = {}

    def _build(sketch: str) -> Path:
        if sketch in built:
            return built[sketch]
        exe = out_dir / sketch
        cmd = [
            *_cxx().split(),
            "-std=c++17",
            "-O0",
            "-w",
            "-DARDUINOJSON_ENABLE_PROGMEM=0",
            "-DARDUINOJSON_ENABLE_ARDUINO_STRING=0",
            "-DARDUINOJSON_ENABLE_ARDUINO_STREAM=0",
            "-DARDUINOJSON_ENABLE_ARDUINO_PRINT=0",
            "-include",
            str(STUB / "json_fstr.h"),
            f"-I{STUB}",
            f"-I{LIB_SRC}",
            f"-I{FIRMWARE / sketch}",
            f"-I{_arduinojson()}",
            f'-DSKETCH="{FIRMWARE / sketch / (sketch + ".ino")}"',
            MEGA,
            str(HARNESS),
            str(STUB / "stub.cpp"),
            *sorted(str(p) for p in LIB_SRC.glob("*.cpp")),
            "-o",
            str(exe),
        ]
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        built[sketch] = exe
        return exe

    return _build


@pytest.fixture
def run(build, tmp_path):
    def _run(script: Script) -> Result:
        path = tmp_path / f"{script.sketch}.txt"
        path.write_text(script.text())
        out = subprocess.run([str(build(script.sketch)), str(path)], check=True, capture_output=True, text=True)
        events, chains, appends, high = [], [], [], []
        for line in out.stdout.splitlines():
            if line.startswith("{"):
                events.append(json.loads(line))
            elif line.startswith("#chain "):
                tick, *fields = line[len("#chain ") :].split()
                row = dict(f.split("=") for f in fields)
                aux_at = [] if row["aux_at"] == "-" else [int(i) for i in row["aux_at"].split(",")]
                chains.append(
                    {"tick": int(tick), "steps": int(row["steps"]), "aux_at": aux_at, "c1_aux": int(row["c1_aux"])}
                )
            elif line.startswith("#append "):
                appends.append({k: int(v) for k, v in (f.split("=") for f in line.split()[1:])})
            elif line.startswith("#high "):
                pin, start, end = (int(x) for x in line.split()[1:])
                high.append((pin, start, end))
        return Result(events, chains, appends, high)

    return _run


def armed_session(sketch: str, *aux: dict, rewards: bool = True) -> Script:
    """Configure AUX, arm the RH lever and AUX, and start the session."""
    script = Script(sketch)
    setup = [
        *(EVERY_PRESS_REWARDS[sketch] if rewards else []),
        {"cmd": 1001},
        {"cmd": 1472, "duration": 500},
        {"cmd": 1481, "probability": 100},
        {"cmd": 1484, "seed": 12345},
        *aux,
        {"cmd": 1401},
        {"cmd": 101},
    ]
    script.send(*setup)
    if sketch == "vi" and rewards:
        script.window_period = VI_PERIOD_MS
    return script


def session_start(script: Script) -> int:
    """The tick SESSION_START ran on: session timestamps count from it."""
    return next(t for t, c in script.cmds if c.get("cmd") == 101)


# --- A pulse in flight is never extended ----------------------------------------------


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_continuous_high_never_exceeds_the_duration_under_rapid_rewards(run, sketch):
    script = armed_session(sketch)
    for at in range(200, 2200, 100):
        script.press(at)
    script.end = 3000
    result = run(script)
    runs = result.runs()
    assert len(runs) >= 3, f"{sketch}: expected several separate shocks: {runs}"
    assert max(end - start for start, end in runs) <= 500, f"{sketch}: a pulse was extended: {runs}"


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_reward_during_a_pulse_makes_no_draw(run, sketch):
    """The overlapped reward logs SHOCK_SUPPRESSED (reason pulse_active) and leaves the block untouched."""
    script = armed_session(
        sketch, {"cmd": 1472, "duration": 250}, {"cmd": 1480, "mode": 1}, {"cmd": 1483, "n": 5}, {"cmd": 1482, "k": 2}
    )
    for at in range(200, 6200, 100):
        script.press(at)
    script.end = 6500
    outcomes = run(script).aux_outcomes()
    suppressed = [e for e in outcomes if e["event"] == "SHOCK_SUPPRESSED"]
    assert suppressed, f"{sketch}: no reward landed inside a pulse"
    assert all(e.get("reason") == "pulse_active" for e in suppressed), suppressed
    assert all(e["start_timestamp"] == e["end_timestamp"] for e in suppressed), suppressed
    drawn = "".join("S" if e["event"] == "SHOCK" else "." for e in outcomes if e["event"] != "SHOCK_SUPPRESSED")
    assert drawn[:20] == GOLDEN_BLOCK_K2_N5, f"{sketch}: the draw stream moved: {drawn}"


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_reward_after_the_pulse_ends_draws_again(run, sketch):
    """Golden negative: rewards spaced wider than the pulse are never suppressed."""
    script = armed_session(sketch)
    for at in range(200, 4200, 600):
        script.press(at)
    script.end = 5000
    outcomes = run(script).aux_outcomes()
    assert [e["event"] for e in outcomes] == ["SHOCK"] * 7


# --- The line stays LOW for at least AUX_MIN_GAP_MS between pulses --------------------

#: AuxOutput.h AUX_MIN_GAP_MS: a level-triggered box sees two pulses closer than this as one long shock.
AUX_MIN_GAP_MS = 10


@pytest.mark.parametrize("after_end", [1, 9, 10, 11])
@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_reward_in_the_low_gap_after_a_shock_is_suppressed(run, sketch, after_end):
    """``end`` is the first LOW tick; a reward before end + 10 makes no draw and starts no pulse."""
    duration = 500 if after_end % 2 == 0 else 501  # VI rewards land on every other tick only
    script = armed_session(sketch, {"cmd": 1472, "duration": duration})
    first = script.press(200)
    end = first + duration
    second = script.press(end + after_end - DEBOUNCE_MS)
    assert second - end == after_end
    script.end = second + 1000
    result = run(script)
    outcomes = [(e["event"], e.get("reason")) for e in result.aux_outcomes()]
    if after_end < AUX_MIN_GAP_MS:
        assert outcomes == [("SHOCK", None), ("SHOCK_SUPPRESSED", "pulse_active")], f"{sketch}: {outcomes}"
        assert result.runs() == [(first, end)], f"{sketch}: {result.runs()}"
    else:
        assert outcomes == [("SHOCK", None), ("SHOCK", None)], f"{sketch}: {outcomes}"
        assert result.runs() == [(first, end), (second, second + duration)], f"{sketch}: {result.runs()}"


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_the_low_gap_between_pulses_is_never_under_10_ms_under_rapid_rewards(run, sketch):
    """Rewards land 1-15 ms after each 60 ms pulse would end; the line still rests 10 ms between pulses."""
    script = armed_session(sketch, {"cmd": 1472, "duration": 60})
    at = 200
    for spacing in [*range(1, 16)] * 3:
        at = script.press(at, ms=30) - DEBOUNCE_MS + 60 + spacing
    script.end = at + 500
    result = run(script)
    runs = result.runs()
    gaps = [start - end for (_, end), (start, _) in zip(runs, runs[1:])]
    assert len(runs) >= 10, f"{sketch}: {runs}"
    assert min(gaps) >= AUX_MIN_GAP_MS, f"{sketch}: low gaps {gaps}"
    assert any(e.get("reason") == "pulse_active" for e in result.aux_outcomes()), f"{sketch}: the gap was never hit"


@pytest.mark.parametrize("after_end", [1, 9, 10])
@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_test_in_the_low_gap_is_refused(run, sketch, after_end):
    script = Script(sketch)
    first = script.send({"cmd": 1472, "duration": 500}, {"cmd": 1403}, at=1)
    end = first + 500
    second = script.send({"cmd": 1403}, at=end + after_end)
    script.end = second + 1000
    result = run(script)
    if after_end < AUX_MIN_GAP_MS:
        assert result.runs() == [(first, end)], f"{sketch}: {result.runs()}"
        assert PULSE_ACTIVE_REFUSAL in result.events, f"{sketch}: {result.events}"
    else:
        assert result.runs() == [(first, end), (second, second + 500)], f"{sketch}: {result.runs()}"
        assert PULSE_ACTIVE_REFUSAL not in result.events


@pytest.mark.parametrize("after_off", [4, 10])  # even: VI rewards land on every other tick only
@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_the_low_gap_runs_from_a_forced_off(run, sketch, after_off):
    """A pulse cut short by DISARM rests the line 10 ms from the cut, not from its planned end."""
    script, cut = _shock_then(sketch, {"cmd": 1400}, {"cmd": 1401})
    second = script.press(cut + after_off - DEBOUNCE_MS)
    assert second - cut == after_off
    result = run(script)
    rewarded = cut - 100
    outcomes = [(e["event"], e.get("reason")) for e in result.aux_outcomes()]
    if after_off < AUX_MIN_GAP_MS:
        assert outcomes == [("SHOCK", None), ("SHOCK_SUPPRESSED", "pulse_active")], f"{sketch}: {outcomes}"
        assert result.runs() == [(rewarded, cut)], f"{sketch}: {result.runs()}"
    else:
        assert outcomes == [("SHOCK", None), ("SHOCK", None)], f"{sketch}: {outcomes}"
        assert result.runs() == [(rewarded, cut), (second, second + 500)], f"{sketch}: {result.runs()}"


@pytest.mark.parametrize("after_end", [5, 10])
@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_test_right_after_end_waits_out_the_gap_from_the_cut_shock(run, sketch, after_end):
    script, ended = _shock_then(sketch, {"cmd": 100})
    sent = script.send({"cmd": 1403}, at=ended + after_end)
    script.end = sent + 1000
    result = run(script)
    rewarded = ended - 100
    if after_end < AUX_MIN_GAP_MS:
        assert result.runs() == [(rewarded, ended)], f"{sketch}: {result.runs()}"
        assert PULSE_ACTIVE_REFUSAL in result.events, f"{sketch}: {result.events}"
    else:
        assert result.runs() == [(rewarded, ended), (sent, sent + 500)], f"{sketch}: {result.runs()}"


@pytest.mark.parametrize("after_start", [5, 11])  # odd: VI rewards land on every other tick only
@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_test_pulse_cut_by_start_rests_the_line_into_the_session(run, sketch, after_start):
    script = Script(sketch)
    tested = script.send(
        *EVERY_PRESS_REWARDS[sketch],
        {"cmd": 1001},
        {"cmd": 1472, "duration": 500},
        {"cmd": 1481, "probability": 100},
        {"cmd": 1401},
        {"cmd": 1403},
    )
    start = script.send({"cmd": 101}, at=tested + 100)
    if sketch == "vi":
        script.window_period = VI_PERIOD_MS
    rewarded = script.press(start + after_start - DEBOUNCE_MS)
    assert rewarded - start == after_start
    script.end = rewarded + 1000
    result = run(script)
    outcomes = [(e["event"], e.get("reason")) for e in result.aux_outcomes()]
    if after_start < AUX_MIN_GAP_MS:
        assert outcomes == [("SHOCK_SUPPRESSED", "pulse_active")], f"{sketch}: {outcomes}"
        assert result.runs() == [(tested, start)], f"{sketch}: {result.runs()}"
    else:
        assert outcomes == [("SHOCK", None)], f"{sketch}: {outcomes}"
        assert result.runs() == [(tested, start), (rewarded, rewarded + 500)], f"{sketch}: {result.runs()}"


# --- The AUX step of reward chain 0 ---------------------------------------------------

#: Every command that rebuilds reward chain 0 (ReconfigureChain() paths), the AUX
#: setters that patch the step in place, and a command that changes nothing.
_REBUILDS = [
    {"cmd": 1484, "seed": 1},
    {"cmd": 372, "duration": 900},
    {"cmd": 472, "duration": 900},
    {"cmd": 482, "duration": 900},
    {"cmd": 672, "duration": 900},
    {"cmd": 377, "delay": 100},
    {"cmd": 477, "delay": 100},
    {"cmd": 487, "delay": 100},
    {"cmd": 673, "delay": 100},
    {"cmd": 378, "filter": 1},
    {"cmd": 388, "filter": 2},
    {"cmd": 478, "filter": 1},
    {"cmd": 488, "filter": 0},
    {"cmd": 221, "pump2": True},
    {"cmd": 221, "pump2": False},
    {"cmd": 684},
    {"cmd": 681},
    {"cmd": 104, "enable": True},
    {"cmd": 104, "enable": False},
    {"cmd": 1472, "duration": 300},
    {"cmd": 1477, "delay": 50},
]
_REBUILDS_BY_SKETCH = {
    "fr": [{"cmd": 685}, {"cmd": 681}],
    "pr": [{"cmd": 685}, {"cmd": 681}, {"cmd": 205, "step": 2}],
    "vi": [{"cmd": 204, "interval": 3000}],
}


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_chain_0_holds_exactly_one_aux_step_last_after_every_rebuild(run, sketch):
    script = Script(sketch)
    script.send(*_REBUILDS, *_REBUILDS_BY_SKETCH[sketch], {"cmd": 101})
    # Mid-session: SET_VI_INTERVAL on VI, a duration change elsewhere, then RH-only laser, an AUX setter, END.
    mid = {"cmd": 204, "interval": 2000} if sketch == "vi" else {"cmd": 372, "duration": 700}
    tick = script.send(mid, at=script.next_tick + 50)
    script.send({"cmd": 684}, {"cmd": 1472, "duration": 400}, {"cmd": 100}, at=tick + 1)
    script.end = script.next_tick + 300
    chains = run(script).chains
    assert len(chains) == len(script.cmds)
    for row in chains:
        assert row["steps"] == 6, f"{sketch}: {row}"
        assert row["aux_at"] == [5], f"{sketch}: AUX is not the single last step: {row}"
        assert row["c1_aux"] == 0, f"{sketch}: chain 1 carries AUX: {row}"


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_append_reports_a_full_chain(run, sketch):
    script = Script(sketch, extra=["full_append 5"], end=10)
    assert run(script).appends == [{"ok": 0, "steps": 6}]


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_arm_is_refused_when_chain_0_has_no_aux_step(run, sketch):
    script = Script(sketch, extra=["drop_aux 3"])
    script.send({"cmd": 1472, "duration": 500}, at=1)
    script.send({"cmd": 1401}, at=4)
    script.end = 10
    events = run(script).events
    assert {
        "level": "006",
        "device": "AUX",
        "error_code": "AUX_UNCONFIGURED",
        "command": 1401,
        "desc": "AUX step missing from the reward chain",
    } in events
    assert not any(e.get("device") == "AUX" and e.get("desc") == "ARMED" for e in events)


@pytest.mark.parametrize("sketch", ("fr", "pr"))
def test_aux_setters_mid_session_keep_the_press_count(run, sketch):
    """Duration and onset delay patch the AUX step in place; a chain rebuild would zero pressCount."""
    script = Script(sketch)
    script.send(
        {"cmd": 1074, "timeout": 0},
        {"cmd": 201, "ratio": 3},
        {"cmd": 205, "step": 0},
        {"cmd": 372, "duration": 100},
        {"cmd": 1001},
        {"cmd": 1472, "duration": 100},
        {"cmd": 1481, "probability": 100},
        {"cmd": 1401},
        {"cmd": 101},
    )
    script.press(200)
    script.press(400)
    script.send({"cmd": 1472, "duration": 150}, {"cmd": 1477, "delay": 200}, at=600)
    rewarded = script.press(800)
    script.end = 1500
    start = session_start(script)
    shocks = [e for e in run(script).aux_outcomes() if e["event"] == "SHOCK"]
    assert [(e["start_timestamp"], e["end_timestamp"]) for e in shocks] == [
        (rewarded + 200 - start, rewarded + 350 - start),
    ], f"{sketch}: the third press did not reward with the patched step: {shocks}"


# --- Pins -----------------------------------------------------------------------------


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_raw_idn_query_drops_a_pulse(run, sketch):
    script = Script(sketch, extra=["cmd 100 *IDN?"])
    script.send({"cmd": 1472, "duration": 2000}, {"cmd": 1403}, at=1)
    script.end = 200
    result = run(script)
    assert result.high_at(50), f"{sketch}: the test pulse never started"
    assert not result.high_at(101), f"{sketch}: pulse survived *IDN?: {result.runs()}"


@pytest.mark.parametrize("command", [1176, 376, 1076, 976], ids=["slm", "cue", "lever_rh", "microscope_trig"])
@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_other_pin_setters_refuse_the_aux_pin(run, sketch, command):
    pin = 12  # free on every Mega sketch, and in the SLM's PCINT0 group
    script = Script(sketch)
    script.send({"cmd": 1476, "pin": pin}, {"cmd": command, "pin": pin}, at=1)
    script.end = 5
    events = run(script).events
    assert {
        "level": "006",
        "device": "AUX",
        "error_code": "PIN_IN_USE_BY_AUX",
        "desc": "Pin in use by AUX",
        "command": command,
        "pin": pin,
    } in events, f"{sketch}: {events}"
    moved = [e for e in events if e.get("level") == "000" and e.get("value") == pin and e.get("device") != "AUX"]
    assert not moved, f"{sketch}: the setter took the AUX pin: {moved}"


# --- A pulse in flight drops within one tick ------------------------------------------


def _shock_then(sketch: str, *after: dict, gap: int = 100) -> tuple[Script, int]:
    """A rewarded press starts a 500 ms shock; ``after`` is sent ``gap`` ms into it."""
    script = armed_session(sketch)
    rewarded = script.press(200)
    last = script.send(*after, at=rewarded + gap)
    script.end = last + 1000
    return script, rewarded + gap


@pytest.mark.parametrize(
    "after",
    [[{"cmd": 100}], [{"cmd": 105, "paused": True}], [{"cmd": 102}], [{"cmd": 1400}], [{"cmd": 1476, "pin": 30}]],
    ids=["end", "pause", "identify", "disarm", "pin_change"],
)
@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_pulse_in_flight_drops_within_one_tick(run, sketch, after):
    script, sent = _shock_then(sketch, *after)
    script.extra.append("watch 30")
    result = run(script)
    assert result.high_at(sent - 1), f"{sketch}: no pulse was in flight: {result.runs()}"
    assert not result.high_at(sent + 1), f"{sketch}: pulse outlived the command: {result.runs()}"
    assert not result.runs(30), f"{sketch}: the new pin went HIGH: {result.runs(30)}"


@pytest.mark.parametrize("enable", [True, False], ids=["test_mode_on", "test_mode_off"])
@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_test_mode_toggle_drops_a_pulse(run, sketch, enable):
    script = Script(sketch)
    script.send({"cmd": 1472, "duration": 2000}, {"cmd": 1485, "enable": True}, at=1)
    if not enable:
        script.send({"cmd": 104, "enable": True})
    script.send({"cmd": 1403})
    sent = script.send({"cmd": 104, "enable": enable}, at=script.next_tick + 100)
    script.end = sent + 100
    result = run(script)
    assert result.high_at(sent - 1), f"{sketch}: no pulse was in flight: {result.runs()}"
    assert not result.high_at(sent + 1), f"{sketch}: pulse outlived TEST_MODE: {result.runs()}"


# --- A test pulse is refused while the shock is on ------------------------------------

PULSE_ACTIVE_REFUSAL = {
    "level": "006",
    "device": "AUX",
    "error_code": "AUX_PULSE_ACTIVE",
    "command": 1403,
    "desc": "AUX pulse in progress: test refused",
}

SESSION_ACTIVE_REFUSAL = {
    "level": "006",
    "device": "AUX",
    "error_code": "AUX_SESSION_ACTIVE",
    "command": 1403,
    "desc": "Session running: test refused",
}


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_test_during_a_test_pulse_is_refused_and_the_pulse_keeps_its_end(run, sketch):
    script = Script(sketch)
    first = script.send({"cmd": 1472, "duration": 500}, {"cmd": 1403}, at=1)
    script.send({"cmd": 1403}, at=first + 200)
    script.end = first + 1500
    result = run(script)
    assert result.runs() == [(first, first + 500)], f"{sketch}: the pulse was restarted: {result.runs()}"
    assert PULSE_ACTIVE_REFUSAL in result.events, f"{sketch}: {result.events}"
    fired = [e for e in result.events if e.get("device") == "AUX_1" and e.get("value") == "FIRED"]
    assert len(fired) == 1, f"{sketch}: {fired}"


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_test_during_a_reward_shock_is_refused(run, sketch):
    """In a session the session refusal comes first; the shock keeps its end either way."""
    script, sent = _shock_then(sketch, {"cmd": 1403})
    result = run(script)
    rewarded = sent - 100
    assert result.runs() == [(rewarded, rewarded + 500)], f"{sketch}: {result.runs()}"
    assert SESSION_ACTIVE_REFUSAL in result.events, f"{sketch}: {result.events}"


@pytest.mark.parametrize("paused", [False, True], ids=["running", "paused"])
@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_test_during_a_session_is_refused(run, sketch, paused):
    """A test shock would reach the animal with no SHOCK event in the session data."""
    script = armed_session(sketch, rewards=False)
    if paused:
        script.send({"cmd": 105, "paused": True}, at=290)
    script.send({"cmd": 1403}, at=300)
    script.end = 1000
    result = run(script)
    assert not result.runs(), f"{sketch}: a test pulse ran in the session: {result.runs()}"
    refusals = [e for e in result.events if e.get("level") == "006"]
    assert refusals == [SESSION_ACTIVE_REFUSAL], f"{sketch}: {refusals}"
    assert not [e for e in result.events if e.get("device") == "AUX_1" and e.get("value") == "FIRED"]


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_test_after_the_session_ends_fires(run, sketch):
    """Golden negative: once END has run, a test pulse is allowed again."""
    script = armed_session(sketch, rewards=False)
    script.send({"cmd": 100}, at=200)
    sent = script.send({"cmd": 1403}, at=300)
    script.end = 1000
    result = run(script)
    assert result.runs() == [(sent, sent + 500)], f"{sketch}: {result.runs()}"
    assert SESSION_ACTIVE_REFUSAL not in result.events


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_test_after_the_pulse_ends_fires(run, sketch):
    """Golden negative: once the pin is LOW again a test pulse runs as usual."""
    script = Script(sketch)
    first = script.send({"cmd": 1472, "duration": 500}, {"cmd": 1403}, at=1)
    second = script.send({"cmd": 1403}, at=first + 600)
    script.end = second + 1000
    result = run(script)
    assert result.runs() == [(first, first + 500), (second, second + 500)], f"{sketch}: {result.runs()}"
    assert not [e for e in result.events if e.get("error_code") == "AUX_PULSE_ACTIVE"]


# --- A queued onset never fires late --------------------------------------------------


@pytest.mark.parametrize(
    "after",
    [[{"cmd": 100}], [{"cmd": 105, "paused": True}, {"cmd": 105, "paused": False}], [{"cmd": 1400}, {"cmd": 1401}]],
    ids=["end", "pause_resume", "disarm_rearm"],
)
@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_queued_onset_does_not_fire_after(run, sketch, after):
    script = armed_session(sketch, {"cmd": 1477, "delay": 1000}, {"cmd": 1485, "enable": True})
    rewarded = script.press(200)
    script.send(*after, at=rewarded + 100)
    script.end = rewarded + 3000
    result = run(script)
    assert not result.aux_outcomes(), f"{sketch}: {result.aux_outcomes()}"
    assert not result.runs(), f"{sketch}: {result.runs()}"


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_queued_onset_fires_when_nothing_interrupts_it(run, sketch):
    """Golden negative for the test above."""
    script = armed_session(sketch, {"cmd": 1477, "delay": 1000})
    rewarded = script.press(200)
    script.end = rewarded + 3000
    result = run(script)
    assert [e["event"] for e in result.aux_outcomes()] == ["SHOCK"]
    assert result.runs() == [(rewarded + 1000, rewarded + 1500)]


def test_a_long_onset_on_vi_fills_the_pending_queue_loudly(run):
    """MAX_PENDING is 16: the 17th queued shock is dropped with E_PENDING_FULL naming AUX."""
    script = armed_session("vi", {"cmd": 1477, "delay": 30000})
    for at in range(200, 2200, 100):
        script.press(at)
    script.end = 2500
    errors = [e for e in run(script).events if e.get("error_code") == "E_PENDING_FULL"]
    assert errors, "no reward overflowed the pending queue"
    assert {e["target"] for e in errors} == {AUX_TYPE}


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_a_test_pulse_does_not_carry_into_a_session(run, sketch):
    """SESSION_START ends test mode, so it drops a pulse left over from AUX_TEST or TEST_CHAIN."""
    script = Script(sketch)
    script.send({"cmd": 1472, "duration": 2000}, {"cmd": 1403}, at=1)
    sent = script.send({"cmd": 101}, at=100)
    script.end = sent + 100
    result = run(script)
    assert result.high_at(sent - 1), f"{sketch}: the test pulse never started"
    assert not result.high_at(sent + 1), f"{sketch}: the test pulse ran into the session: {result.runs()}"


# --- Test-fire never outlives the session it was given for -----------------------------

#: The drain window (SCOPE_DRAIN_MS) keeps AUX armed for 200 ms after END; these commands reach it there.
_DRAIN_TESTS = {
    "test_chain": [("fr", "vi", "pr"), [{"cmd": 103}]],
    # VI's window placement in test mode never rewards this press, so only fr and pr can show it.
    "test_mode_press": [("fr", "pr"), [{"cmd": 104, "enable": True}]],
}


@pytest.mark.parametrize(
    ("sketch", "case"),
    [(sketch, case) for case, (sketches, _) in _DRAIN_TESTS.items() for sketch in sketches],
)
def test_test_fire_ends_at_end_not_at_the_drain(run, sketch, case):
    """END clears test-fire at once; inside the 200 ms drain a test-context reward is suppressed."""
    script = armed_session(sketch, {"cmd": 1485, "enable": True})
    ended = script.send({"cmd": 100}, at=300)
    script.send(*_DRAIN_TESTS[case][1], at=ended + 5)
    if case == "test_mode_press":
        script.press(ended + 10)
    script.end = ended + 1500
    result = run(script)
    assert not result.runs(), f"{sketch}: a test-context shock ran in the drain: {result.runs()}"
    assert [e["event"] for e in result.aux_outcomes()] == ["SHOCK_SUPPRESSED"], f"{sketch}: {result.aux_outcomes()}"


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_session_end_disarms_and_clears_test_fire(run, sketch):
    """After END and the drain, TEST_CHAIN must not deliver a real pulse."""
    script = Script(sketch)
    start = script.send(
        {"cmd": 1472, "duration": 500},
        {"cmd": 1481, "probability": 100},
        {"cmd": 1401},
        {"cmd": 1485, "enable": True},
        {"cmd": 101},
    )
    script.send({"cmd": 100}, at=start + 50)
    chain = script.send({"cmd": 103}, at=start + 600)
    script.end = chain + 1000
    result = run(script)
    assert not result.runs(), f"{sketch}: {result.runs()}"
    assert not result.aux_outcomes(), f"{sketch}: AUX was still armed after the drain: {result.aux_outcomes()}"


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_identify_clears_test_fire(run, sketch):
    """IDENTIFY between sessions ends the opt-in: a re-armed TEST_CHAIN is suppressed."""
    script = Script(sketch)
    script.send(
        {"cmd": 1472, "duration": 500},
        {"cmd": 1481, "probability": 100},
        {"cmd": 1401},
        {"cmd": 1485, "enable": True},
        {"cmd": 102},
        {"cmd": 1401},
        {"cmd": 103},
        at=1,
    )
    script.end = 1000
    result = run(script)
    assert not result.runs(), f"{sketch}: {result.runs()} {result.aux_outcomes()}"
    assert [e["event"] for e in result.aux_outcomes()] == ["SHOCK_SUPPRESSED"], f"{sketch}: {result.aux_outcomes()}"


# --- ARM never collects a reward made while disarmed -----------------------------------


@pytest.mark.parametrize("sketch", AUX_SKETCHES)
def test_arm_drops_an_onset_queued_while_disarmed(run, sketch):
    """A reward made while AUX was disarmed must not shock because ARM came during its onset delay."""
    script = Script(sketch)
    script.send(
        *EVERY_PRESS_REWARDS[sketch],
        {"cmd": 1001},
        {"cmd": 1472, "duration": 500},
        {"cmd": 1481, "probability": 100},
        {"cmd": 1484, "seed": 12345},
        {"cmd": 1477, "delay": 1000},
        {"cmd": 101},
    )
    if sketch == "vi":
        script.window_period = VI_PERIOD_MS
    rewarded = script.press(200)
    script.send({"cmd": 1401}, at=rewarded + 100)
    script.end = rewarded + 3000
    result = run(script)
    assert not result.runs(), f"{sketch}: {result.runs()} {result.aux_outcomes()}"
    assert not result.aux_outcomes(), f"{sketch}: {result.aux_outcomes()}"

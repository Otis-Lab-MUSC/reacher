"""Simulated AUX (tail-shock TTL) output: the draw, the events and the safety rules.

The simulator's ``AuxDraw`` is a bit-for-bit port of firmware ``AuxDraw.h``, so
the golden vectors here are the same ones the bench test checks on a real Mega
(build plan section 3).
"""

import json
import queue
import time

import pytest

from reacher.kernel import simulator
from reacher.kernel.simulator import PIN_AUX, AuxDraw, FirmwareSimulator

GOLDEN_FIRST_FIVE = [3336926330, 1697253807, 2816511904, 1955480042, 718842323]
GOLDEN_INDEPENDENT_P30 = ".SS.S......S...S.SS."
GOLDEN_BLOCK_K2_N5 = "S..S.SS...S.S...S.S."

CONFIGURE = {"cmd": 1472, "duration": 500}  # AUX defaults to unconfigured (duration 0): arm refuses
ARM = (1001, CONFIGURE, 1401)  # RH lever + AUX; FR1 by default, fr timeout defaults to 0
OUTCOMES = ("SHOCK", "SHOCK_OMITTED", "SHOCK_SUPPRESSED")


def _drain(q):
    out = []
    while not q.empty():
        out.append(json.loads(q.get_nowait()))
    return out


def _sim(paradigm="fr", seed=1):
    q = queue.Queue()
    return FirmwareSimulator(q, paradigm=paradigm, seed=seed, realtime=False), q


def _send(sim, *cmds):
    for c in cmds:
        sim.handle_command(c if isinstance(c, dict) else {"cmd": c})


def run(commands=(), arm=ARM, horizon_ms=600_000, seed=1, paradigm="fr"):
    sim, q = _sim(paradigm, seed)
    _send(sim, *arm, *commands)
    sim.start()
    sim.run_until(horizon_ms)
    return sim, _drain(q)


def aux_events(msgs):
    return [m for m in msgs if m.get("level") == "007" and m.get("device") == "AUX_1"]


def draws(msgs):
    """The AUX outcomes that made a draw: a reward inside a pulse is suppressed without one."""
    return [m for m in aux_events(msgs) if m["event"] != "SHOCK_SUPPRESSED"]


def pattern(msgs):
    return "".join("S" if m["event"] == "SHOCK" else "." for m in draws(msgs))


def rewards(msgs):
    return [m for m in msgs if m.get("level") == "007" and m.get("device") == "PUMP_1"]


SEED_12345 = {"cmd": 1484, "seed": 12345}

#: The Mega sketches that carry the AUX output, exactly.
AUX_PARADIGMS = ("fr", "vi", "pr")
aux_paradigms = pytest.mark.parametrize("paradigm", AUX_PARADIGMS)


# --- The draw itself ------------------------------------------------------


def test_golden_first_five_outputs():
    d = AuxDraw()
    d.reset(12345, 0, 1)
    assert [d.next() for _ in range(5)] == GOLDEN_FIRST_FIVE


def test_golden_independent_and_block():
    d = AuxDraw()
    d.reset(12345, 2, 5)
    assert "".join("S" if d.draw_independent(30) else "." for _ in range(20)) == GOLDEN_INDEPENDENT_P30
    d.reset(12345, 2, 5)
    assert "".join("S" if d.draw_block() else "." for _ in range(20)) == GOLDEN_BLOCK_K2_N5


def test_golden_negative_wrong_seed_does_not_match():
    d = AuxDraw()
    d.reset(12346, 2, 5)
    assert "".join("S" if d.draw_independent(30) else "." for _ in range(20)) != GOLDEN_INDEPENDENT_P30


def test_zero_seed_never_sticks_the_prng():
    d = AuxDraw()
    d.reset(0, 0, 1)
    assert d.next() != 0


# --- A simulated session reproduces the golden vectors -----------------------


def test_session_independent_p30_matches_golden():
    _, msgs = run([SEED_12345, {"cmd": 1481, "probability": 30}])
    assert pattern(msgs)[:20] == GOLDEN_INDEPENDENT_P30


def test_session_block_k2_n5_matches_golden():
    _, msgs = run([SEED_12345, {"cmd": 1480, "mode": 1}, {"cmd": 1483, "n": 5}, {"cmd": 1482, "k": 2}])
    assert pattern(msgs)[:20] == GOLDEN_BLOCK_K2_N5


def test_independent_rate_over_1000_rewards():
    _, msgs = run([{"cmd": 1481, "probability": 30}], horizon_ms=8_000_000, seed=7)
    outcomes = pattern(msgs)
    assert len(outcomes) >= 1000, f"only {len(outcomes)} rewards in the horizon"
    rate = outcomes[:1000].count("S") / 1000
    assert 0.25 <= rate <= 0.35, rate


@pytest.mark.parametrize(("k", "n"), [(2, 5), (0, 4), (3, 3), (1, 10)])
def test_block_mode_gives_exactly_k_per_n(k, n):
    _, msgs = run([{"cmd": 1480, "mode": 1}, {"cmd": 1483, "n": n}, {"cmd": 1482, "k": k}], seed=3)
    outcomes = pattern(msgs)
    full = len(outcomes) // n * n
    assert full >= 4 * n
    for i in range(0, full, n):
        assert outcomes[i:i + n].count("S") == k, (i, outcomes[i:i + n])


def test_one_outcome_per_reward_and_shock_spans_the_pulse():
    _, msgs = run([
        {"cmd": 472, "duration": 100}, {"cmd": 1481, "probability": 50}, {"cmd": 1472, "duration": 250},
    ], arm=(1001, CONFIGURE, 1401, 401))
    rewarded, aux = rewards(msgs), aux_events(msgs)
    assert len(rewarded) > 10
    assert [m["start_timestamp"] for m in aux] == [m["start_timestamp"] for m in rewarded]
    for m in aux:
        assert m["pin"] == PIN_AUX
        assert m["event"] in ("SHOCK", "SHOCK_OMITTED") or m.get("reason") == "pulse_active"
        width = m["end_timestamp"] - m["start_timestamp"]
        assert width == (250 if m["event"] == "SHOCK" else 0)


@aux_paradigms
def test_a_reward_inside_a_pulse_is_suppressed_without_a_draw(paradigm):
    """Aux::Fire never extends a pulse: the overlapped reward logs SHOCK_SUPPRESSED, reason pulse_active."""
    sim, q = _sim(paradigm)
    _send(sim, *ARM, {"cmd": 1481, "probability": 100})
    sim.start()
    _drain(q)
    t = sim._clock
    sim._fire_chain(0, t)
    state = sim._aux_draw.state
    sim._fire_chain(0, t + 500)  # the pulse is still HIGH on its last tick
    sim._fire_chain(0, t + 510)
    events = aux_events(_drain(q))
    assert [(m["event"], m.get("reason")) for m in events] == [
        ("SHOCK", None), ("SHOCK_SUPPRESSED", "pulse_active"), ("SHOCK", None),
    ]
    assert events[1]["start_timestamp"] == events[1]["end_timestamp"] == t + 500
    assert sim._aux_draw.state != state  # only the third reward drew


#: AuxOutput.h AUX_MIN_GAP_MS.
AUX_MIN_GAP_MS = 10


@aux_paradigms
@pytest.mark.parametrize("after_end", [1, 9, 10, 11])
def test_a_reward_in_the_low_gap_after_a_shock_is_suppressed(paradigm, after_end):
    """Aux::PulseActive: the line rests LOW for 10 ms after it went LOW; a reward there makes no draw."""
    sim, q = _sim(paradigm)
    _send(sim, *ARM, {"cmd": 1481, "probability": 100})
    sim.start()
    _drain(q)
    end = sim._clock + 500
    sim._fire_chain(0, end - 500)
    state = sim._aux_draw.state
    sim._fire_chain(0, end + after_end)
    events = [(m["event"], m.get("reason")) for m in aux_events(_drain(q))]
    if after_end < AUX_MIN_GAP_MS:
        assert events == [("SHOCK", None), ("SHOCK_SUPPRESSED", "pulse_active")]
        assert sim._aux_draw.state == state
    else:
        assert events == [("SHOCK", None), ("SHOCK", None)]


@aux_paradigms
@pytest.mark.parametrize("after_off", [5, 10])
def test_the_low_gap_runs_from_a_forced_off(paradigm, after_off):
    """A pulse cut short by DISARM rests the line 10 ms from the cut, as Aux::ForceOff does."""
    sim, q = _sim(paradigm)
    _send(sim, *ARM, {"cmd": 1481, "probability": 100})
    sim.start()
    sim._fire_chain(0, 0)
    sim.run_until(100)
    _send(sim, 1400, 1401)
    _drain(q)
    sim._fire_chain(0, 100 + after_off)
    expected = ("SHOCK_SUPPRESSED", "pulse_active") if after_off < AUX_MIN_GAP_MS else ("SHOCK", None)
    assert [(m["event"], m.get("reason")) for m in aux_events(_drain(q))] == [expected]


def test_a_test_pulse_also_blocks_a_reward_draw(wall):
    """In test mode a reward that lands inside a test pulse makes no draw."""
    sim, q = _sim()
    _send(sim, *ARM, {"cmd": 1481, "probability": 100}, {"cmd": 1485, "enable": True}, {"cmd": 104, "enable": True})
    _send(sim, 1403)
    _drain(q)
    state = sim._aux_draw.state
    sim._fire_chain(0, 100)
    assert [m.get("reason") for m in aux_events(_drain(q))] == ["pulse_active"]
    assert sim._aux_draw.state == state


def test_disarmed_aux_logs_nothing():
    _, msgs = run([{"cmd": 1481, "probability": 100}], arm=(1001,))
    assert not aux_events(msgs)


def test_disarm_mid_session_stops_outcomes():
    sim, q = _sim()
    _send(sim, *ARM, {"cmd": 1481, "probability": 100})
    sim.start()
    sim.run_until(60_000)
    before = len(aux_events(_drain(q)))
    _send(sim, 1400)
    sim.run_until(120_000)
    assert before > 0
    assert not aux_events(_drain(q))


def test_lite_and_other_sketches_have_no_aux():
    for paradigm in ("fr_lite", "vi_lite", "pr_lite", "omission", "omission_lite", "pavlovian"):
        sim, msgs = run([{"cmd": 1481, "probability": 100}], paradigm=paradigm)
        assert not aux_events(msgs), paradigm
        assert not any(m.get("device") == "AUX" for m in msgs), paradigm
        assert all(step.target != "AUX" for step in sim._chains[0]), paradigm


@aux_paradigms
def test_aux_is_the_last_step_of_chain_0(paradigm):
    sim, _ = _sim(paradigm)
    _send(sim, {"cmd": 1477, "delay": 40}, {"cmd": 1472, "duration": 300})
    last = sim._chains[0][-1]
    assert len(sim._chains[0]) == 6
    assert (last.target, last.offset, last.param, last.source_filter) == ("AUX", 40, 300, None)


# --- Config line, seed and acks --------------------------------------------


@aux_paradigms
def test_session_start_reports_one_aux_config_line_with_seed(paradigm):
    _, msgs = run([SEED_12345, {"cmd": 1481, "probability": 30}], horizon_ms=0, paradigm=paradigm)
    cfg = [m for m in msgs if m.get("level") == "000" and m.get("device") == "AUX" and "param" not in m]
    assert cfg == [{
        "level": "000", "device": "AUX", "armed": True, "duration": 500, "onset_delay": 0, "mode": 0,
        "probability": 30, "block_k": 0, "block_n": 0, "seed": 12345, "test_fire": False,
    }]


def test_auto_seed_is_reported_and_reproduces_the_stream():
    _, msgs = run([{"cmd": 1481, "probability": 30}], seed=11)
    cfg = next(m for m in msgs if m.get("device") == "AUX" and "seed" in m and "param" not in m)
    assert cfg["seed"] != 0 and cfg["seed"] % 2 == 1
    # Replaying with the reported seed gives the same outcomes: the seed is the record.
    _, replay = run([{"cmd": 1484, "seed": cfg["seed"]}, {"cmd": 1481, "probability": 30}], seed=11)
    assert pattern(replay) == pattern(msgs)


def test_aux_auto_seed_does_not_perturb_the_rest_of_the_session():
    _, with_aux = run([{"cmd": 1481, "probability": 30}], seed=5)
    _, without = run(arm=(1001,), seed=5)
    strip = [m for m in with_aux if m.get("device") not in ("AUX", "AUX_1")]
    assert [m for m in strip if m.get("level") == "007"] == [m for m in without if m.get("level") == "007"]


@aux_paradigms
def test_arm_refused_while_unconfigured(paradigm):
    sim, q = _sim(paradigm)
    _send(sim, 1401)
    assert _drain(q) == [{
        "level": "006", "device": "AUX", "error_code": "AUX_UNCONFIGURED", "command": 1401,
        "desc": "AUX not configured: set duration (and block N in block mode) first",
    }]
    assert not sim.aux_armed


def test_test_fire_refused_while_unconfigured():
    sim, q = _sim()
    _send(sim, 1403)
    assert [m["error_code"] for m in _drain(q)] == ["AUX_UNCONFIGURED"]


def test_arm_accepted_once_duration_is_set_in_independent_mode():
    sim, _ = _sim()
    _send(sim, {"cmd": 1472, "duration": 300}, 1401)
    assert sim.aux_armed


def test_block_mode_with_n_unset_refuses_arm():
    sim, q = _sim()
    _send(sim, CONFIGURE, {"cmd": 1480, "mode": 1})
    _drain(q)
    _send(sim, 1401)
    assert [m["error_code"] for m in _drain(q)] == ["AUX_UNCONFIGURED"]
    assert not sim.aux_armed
    _send(sim, {"cmd": 1483, "n": 5}, 1401)
    assert sim.aux_armed


def test_pin_change_mid_pulse_drops_the_pulse_and_reports_the_new_pin():
    sim, q = _sim()
    _send(sim, *ARM, {"cmd": 1481, "probability": 100})
    sim.start()
    _drain(q)
    sim._fire_chain(0, sim._clock)
    assert sim.aux_pulse_end is not None
    _drain(q)
    _send(sim, {"cmd": 1476, "pin": 30})
    assert sim.aux_pulse_end is None
    assert not sim.aux_armed
    assert _drain(q) == [
        {"level": "001", "device": "AUX", "pin": PIN_AUX, "desc": "DISARMED"},
        {"level": "000", "device": "AUX", "param": "pin", "value": 30},
    ]


def test_a_later_pulse_reports_the_new_pin():
    sim, q = _sim()
    _send(sim, *ARM, {"cmd": 1481, "probability": 100}, {"cmd": 1476, "pin": 30}, 1401)
    sim.start()
    _drain(q)
    sim._fire_chain(0, sim._clock)
    assert [m["pin"] for m in aux_events(_drain(q))] == [30]


def test_setters_ack_the_effective_value():
    sim, q = _sim()
    _send(sim, {"cmd": 1472, "duration": 99999}, {"cmd": 1472, "duration": 0}, {"cmd": 1477, "delay": 700000},
          {"cmd": 1480, "mode": 5}, {"cmd": 1481, "probability": 150}, {"cmd": 1483, "n": 0},
          {"cmd": 1483, "n": 500}, {"cmd": 1482, "k": 250}, {"cmd": 1484, "seed": -1},
          {"cmd": 1485, "enable": True})
    acks = [(m["param"], m["value"]) for m in _drain(q) if m.get("device") == "AUX"]
    assert acks == [
        ("duration", 5000), ("duration", 1), ("onset_delay", 600000), ("mode", 1), ("probability", 100),
        ("block_n", 1), ("block_n", 100), ("block_k", 100), ("seed", 0), ("test_fire", True),
    ]


def test_shrinking_n_reclamps_k_and_acks_it_first():
    sim, q = _sim()
    _send(sim, {"cmd": 1483, "n": 10}, {"cmd": 1482, "k": 8})
    _drain(q)
    _send(sim, {"cmd": 1483, "n": 5})
    assert [(m["param"], m["value"]) for m in _drain(q)] == [("block_k", 5), ("block_n", 5)]
    _send(sim, {"cmd": 1483, "n": 20})
    assert [(m["param"], m["value"]) for m in _drain(q)] == [("block_n", 20)]


def test_aux_test_logs_like_pump_test():
    sim, q = _sim()
    _send(sim, CONFIGURE)
    _drain(q)
    _send(sim, 1403)  # disarmed: AUX_TEST is an explicit operator action, armed or not
    assert _drain(q) == [{"level": "000", "device": "AUX_1", "param": "test", "value": "FIRED"}]


PULSE_ACTIVE_REFUSAL = {
    "level": "006", "device": "AUX", "error_code": "AUX_PULSE_ACTIVE", "command": 1403,
    "desc": "AUX pulse in progress: test refused",
}
SESSION_ACTIVE_REFUSAL = {
    "level": "006", "device": "AUX", "error_code": "AUX_SESSION_ACTIVE", "command": 1403,
    "desc": "Session running: test refused",
}


def test_a_test_during_a_pulse_is_refused_and_the_pulse_keeps_its_end():
    sim, q = _sim()
    _send(sim, CONFIGURE, 1403)
    end = sim.aux_pulse_end
    _drain(q)
    _send(sim, 1403)
    assert _drain(q) == [PULSE_ACTIVE_REFUSAL]
    assert sim.aux_pulse_end == end


@aux_paradigms
@pytest.mark.parametrize("paused", [False, True], ids=["running", "paused"])
def test_a_test_during_a_session_is_refused(paradigm, paused):
    """fr/vi/pr AuxControl: AUX_TEST is refused while a session is active, paused included."""
    sim, q = _sim(paradigm)
    _send(sim, CONFIGURE)
    sim.start()
    sim.run_until(100)
    if paused:
        _send(sim, {"cmd": 105, "paused": True})
    _drain(q)
    _send(sim, 1403)
    assert _drain(q) == [SESSION_ACTIVE_REFUSAL]
    assert sim.aux_pulse_end is None


@aux_paradigms
def test_a_test_after_the_session_ends_fires(paradigm):
    sim, q = _sim(paradigm)
    _send(sim, CONFIGURE)
    sim.start()
    sim.run_until(100)
    sim.stop()
    _drain(q)
    _send(sim, 1403)
    assert _drain(q) == [{"level": "000", "device": "AUX_1", "param": "test", "value": "FIRED"}]


FIRED = {"level": "000", "device": "AUX_1", "param": "test", "value": "FIRED"}


@pytest.fixture
def wall(monkeypatch):
    """The simulator's wall clock (AUX timing outside a session), frozen and moved by hand in ms."""
    clock = {"ms": 1_000_000}
    monkeypatch.setattr(simulator, "_wall_ms", lambda: clock["ms"])
    return clock


@pytest.mark.parametrize("realtime", [False, True], ids=["fast", "realtime"])
@aux_paradigms
def test_a_second_test_long_after_the_first_fires(paradigm, realtime):
    """Outside a session a pulse ends on wall time, in both simulator modes (no clock is ticking)."""
    q = queue.Queue()
    sim = FirmwareSimulator(q, paradigm=paradigm, seed=1, realtime=realtime)
    _send(sim, {"cmd": 1472, "duration": 5}, 1403)
    time.sleep(0.05)
    _drain(q)
    _send(sim, 1403)
    assert _drain(q) == [FIRED]


@aux_paradigms
@pytest.mark.parametrize("after_end", [1, 9, 10])
def test_a_test_after_the_pulse_ends_fires(paradigm, after_end, wall):
    """A test pulse ends on wall time; a second test waits out the 10 ms low gap after it."""
    sim, q = _sim(paradigm)
    _send(sim, CONFIGURE, 1403)
    wall["ms"] += 500 + after_end
    _drain(q)
    _send(sim, 1403)
    assert _drain(q) == [PULSE_ACTIVE_REFUSAL if after_end < AUX_MIN_GAP_MS else FIRED]


@aux_paradigms
def test_a_second_test_chain_with_test_fire_shocks_again(paradigm, wall):
    sim, q = _sim(paradigm)
    _send(sim, CONFIGURE, 1401, {"cmd": 1481, "probability": 100}, {"cmd": 1485, "enable": True}, 103)
    wall["ms"] += 500 + AUX_MIN_GAP_MS
    _send(sim, 103)
    assert [(m["event"], m.get("reason")) for m in aux_events(_drain(q))] == [("SHOCK", None), ("SHOCK", None)]


@aux_paradigms
def test_a_test_chain_inside_the_test_pulse_is_suppressed(paradigm, wall):
    """Golden negative: the wall clock is what moves, so a chain 100 ms into a test pulse still finds it on."""
    sim, q = _sim(paradigm)
    _send(sim, CONFIGURE, 1401, {"cmd": 1481, "probability": 100}, {"cmd": 1485, "enable": True}, 1403)
    wall["ms"] += 100
    _send(sim, 103)
    assert [(m["event"], m.get("reason")) for m in aux_events(_drain(q))] == [("SHOCK_SUPPRESSED", "pulse_active")]


@aux_paradigms
@pytest.mark.parametrize("after_end", [5, 10])
def test_a_test_right_after_end_waits_out_the_gap_from_the_cut_shock(paradigm, after_end, wall):
    """END forces a shock off on the session clock; the low gap carries over onto wall time."""
    sim, q = _sim(paradigm)
    _send(sim, *ARM, {"cmd": 1481, "probability": 100})
    sim.start()
    sim._fire_chain(0, 0)
    sim.run_until(100)
    sim.stop()
    wall["ms"] += after_end
    _drain(q)
    _send(sim, 1403)
    assert _drain(q) == [PULSE_ACTIVE_REFUSAL if after_end < AUX_MIN_GAP_MS else FIRED]


@aux_paradigms
@pytest.mark.parametrize("after_start", [5, 10])
def test_a_test_pulse_cut_by_start_rests_the_line_into_the_session(paradigm, after_start, wall):
    sim, q = _sim(paradigm)
    _send(sim, *ARM, {"cmd": 1481, "probability": 100}, 1403)
    wall["ms"] += 100
    sim.start()
    _drain(q)
    sim._fire_chain(0, after_start)
    expected = ("SHOCK_SUPPRESSED", "pulse_active") if after_start < AUX_MIN_GAP_MS else ("SHOCK", None)
    assert [(m["event"], m.get("reason")) for m in aux_events(_drain(q))] == [expected]


@aux_paradigms
def test_a_test_pulse_long_over_before_start_leaves_no_gap(paradigm, wall):
    sim, q = _sim(paradigm)
    _send(sim, *ARM, {"cmd": 1481, "probability": 100}, 1403)
    wall["ms"] += 60_000
    sim.start()
    _drain(q)
    sim._fire_chain(0, 0)
    assert [m["event"] for m in aux_events(_drain(q))] == ["SHOCK"]


def test_session_end_leaves_no_pulse_a_late_reward_started(wall):
    """In realtime mode the run thread can still run a reward step while stop() joins it; END leaves the line LOW."""
    sim, _ = _sim()
    _send(sim, *ARM, {"cmd": 1481, "probability": 100})
    sim.start()
    force_off = sim._aux_low_for

    def reward_lands_after_the_force_off():
        low_for = force_off()
        sim._fire_chain(0, sim._clock)
        return low_for

    sim._aux_low_for = reward_lands_after_the_force_off
    sim.stop()
    assert sim.aux_pulse_end is None


# --- Test contexts and forced-off rules -----------------------------------


def test_test_chain_is_suppressed_without_touching_the_prng():
    sim, q = _sim()
    _send(sim, CONFIGURE, 1401, SEED_12345, {"cmd": 1481, "probability": 100})
    state = sim._aux_draw.state
    _send(sim, 103)
    events = aux_events(_drain(q))
    assert [m["event"] for m in events] == ["SHOCK_SUPPRESSED"]
    assert events[0]["start_timestamp"] == events[0]["end_timestamp"]
    assert sim._aux_draw.state == state


def test_test_chain_fires_only_with_test_fire_opt_in():
    sim, q = _sim()
    _send(sim, CONFIGURE, 1401, {"cmd": 1481, "probability": 100}, {"cmd": 1485, "enable": True}, 103)
    assert [m["event"] for m in aux_events(_drain(q))] == ["SHOCK"]


def test_test_mode_is_a_test_context_and_session_start_clears_it():
    sim, q = _sim()
    _send(sim, *ARM, {"cmd": 1481, "probability": 100}, {"cmd": 104, "enable": True})
    assert sim._test_mode
    sim.start()
    assert not sim._test_mode
    sim.run_until(60_000)
    assert {m["event"] for m in draws(_drain(q))} == {"SHOCK"}


def test_pause_drops_a_delayed_outcome_like_the_firmware_pending_queue():
    """Scheduler::SetPaused clears pending actions; a delayed AUX step goes with them."""
    sim, q = _sim()
    _send(sim, CONFIGURE, 1401, {"cmd": 1481, "probability": 100}, {"cmd": 1477, "delay": 1000})
    sim.start()
    _drain(q)
    sim._fire_chain(0, sim._clock)
    _send(sim, {"cmd": 105, "paused": True}, {"cmd": 105, "paused": False})
    sim._heap = [e for e in sim._heap if e[2].__name__ == "<lambda>"]  # keep only chain steps
    sim.run_until(sim._clock + 5000)
    assert not aux_events(_drain(q))


@aux_paradigms
def test_pause_drops_a_pulse_in_flight(paradigm):
    """Scheduler::SetPaused(true) forces AUX off: after resume, a reward inside the old pulse's span shocks."""
    sim, q = _sim(paradigm)
    _send(sim, *ARM, {"cmd": 1481, "probability": 100}, {"cmd": 1472, "duration": 2000})
    sim.start()
    _drain(q)
    t = sim._clock
    sim._fire_chain(0, t)
    _send(sim, {"cmd": 105, "paused": True})
    assert sim.aux_pulse_end is None
    _send(sim, {"cmd": 105, "paused": False})
    sim._fire_chain(0, t + 500)
    assert [(m["event"], m.get("reason")) for m in aux_events(_drain(q))] == [("SHOCK", None), ("SHOCK", None)]


def test_pause_outside_a_session_leaves_a_test_pulse_on():
    """Scheduler::SetPaused returns at once with no session, so it never reaches aux->ForceOff()."""
    sim, _ = _sim()
    _send(sim, CONFIGURE, 1403)
    end = sim.aux_pulse_end
    _send(sim, {"cmd": 105, "paused": True})
    assert end is not None and sim.aux_pulse_end == end


@aux_paradigms
def test_a_test_while_paused_after_a_shock_is_refused_for_the_session_not_the_pulse(paradigm):
    sim, q = _sim(paradigm)
    _send(sim, *ARM, {"cmd": 1481, "probability": 100}, {"cmd": 1472, "duration": 2000})
    sim.start()
    sim._fire_chain(0, sim._clock)
    _send(sim, {"cmd": 105, "paused": True})
    _drain(q)
    _send(sim, 1403)
    assert _drain(q) == [SESSION_ACTIVE_REFUSAL]


def test_delayed_outcome_fires_at_reward_plus_delay_when_not_interrupted():
    sim, q = _sim()
    _send(sim, CONFIGURE, 1401, {"cmd": 1481, "probability": 100}, {"cmd": 1477, "delay": 1000})
    sim.start()
    _drain(q)
    t = sim._clock
    sim._fire_chain(0, t)
    sim._heap = [e for e in sim._heap if e[2].__name__ == "<lambda>"]
    sim.run_until(t + 5000)
    assert [(m["event"], m["start_timestamp"]) for m in aux_events(_drain(q))] == [("SHOCK", t + 1000)]


@aux_paradigms
def test_identify_and_session_end_disarm_aux_and_clear_test_fire(paradigm):
    sim, _ = _sim(paradigm)
    _send(sim, CONFIGURE, 1401, {"cmd": 1485, "enable": True}, 102)
    assert not sim.aux_armed and not sim.aux_test_fire
    _send(sim, CONFIGURE, 1401, {"cmd": 1485, "enable": True})
    sim.start()
    sim.run_until(10_000)
    sim.stop()
    assert not sim.aux_armed and not sim.aux_test_fire


@aux_paradigms
def test_identify_clears_test_fire_so_a_rearmed_test_chain_is_suppressed(paradigm):
    sim, q = _sim(paradigm)
    _send(sim, CONFIGURE, {"cmd": 1481, "probability": 100}, 1401, {"cmd": 1485, "enable": True}, 102, 1401)
    _drain(q)
    _send(sim, 103)
    assert [m["event"] for m in aux_events(_drain(q))] == ["SHOCK_SUPPRESSED"]


@aux_paradigms
def test_session_end_disarms_so_a_later_test_chain_reaches_no_shock(paradigm):
    sim, q = _sim(paradigm)
    _send(sim, CONFIGURE, {"cmd": 1481, "probability": 100}, 1401, {"cmd": 1485, "enable": True})
    sim.start()
    sim.run_until(50)
    sim.stop()
    _drain(q)
    _send(sim, 103)
    assert not aux_events(_drain(q))


@aux_paradigms
def test_arm_drops_an_onset_queued_while_disarmed(paradigm):
    """Scheduler::ClearPendingFor(AUX) on ARM: a reward made while disarmed never shocks later."""
    sim, q = _sim(paradigm)
    _send(sim, CONFIGURE, {"cmd": 1481, "probability": 100}, {"cmd": 1477, "delay": 1000})
    sim.start()
    _drain(q)
    sim._fire_chain(0, sim._clock)  # AUX disarmed: the step is queued 1 s out all the same
    _send(sim, 1401)
    sim._heap = [e for e in sim._heap if e[2].__name__ == "<lambda>"]  # keep only chain steps
    sim.run_until(sim._clock + 5000)
    assert not aux_events(_drain(q))


def test_test_mode_suppresses_a_reward_without_touching_the_prng():
    """Test mode alone (not just 'no session') must suppress the pulse."""
    sim, q = _sim()
    _send(sim, *ARM, {"cmd": 1481, "probability": 100})
    sim.start()
    sim._test_mode = True  # isolates the testMode term from the !running term
    _drain(q)
    state = sim._aux_draw.state
    sim._fire_chain(0, sim._clock)
    assert [m["event"] for m in aux_events(_drain(q))] == ["SHOCK_SUPPRESSED"]
    assert sim._aux_draw.state == state
    _send(sim, {"cmd": 1485, "enable": True})
    _drain(q)
    sim._fire_chain(0, sim._clock)
    assert [m["event"] for m in aux_events(_drain(q))] == ["SHOCK"]


def test_pin_conflict_is_refused_and_the_pin_stays():
    sim, q = _sim()
    _send(sim, *ARM)
    _drain(q)
    for taken in (13, 10, 4, 6, 11, 9):  # LED, RH lever, pump, laser, SLM ts, microscope trigger
        _send(sim, {"cmd": 1476, "pin": taken})
        assert _drain(q) == [{
            "level": "006", "device": "AUX", "error_code": "AUX_PIN_CONFLICT",
            "desc": "AUX pin in use by another device", "command": 1476, "pin": taken,
        }]
    assert sim.aux_pin == PIN_AUX
    assert sim.aux_armed


def test_unconfigured_refusal_names_the_command():
    sim, q = _sim()
    _send(sim, 1401, 1403)
    assert [m.get("command") for m in _drain(q) if m.get("error_code") == "AUX_UNCONFIGURED"] == [1401, 1403]


@aux_paradigms
@pytest.mark.parametrize("cmd", [{"cmd": 1400}, {"cmd": 1476, "pin": 30}])
def test_disarm_or_pin_change_drops_a_queued_onset_shock(cmd, paradigm):
    """Scheduler::ClearPendingFor(AUX): a reward's delayed shock must not survive disarm or a pin move."""
    sim, q = _sim(paradigm)
    _send(sim, CONFIGURE, 1401, {"cmd": 1481, "probability": 100}, {"cmd": 1477, "delay": 1000})
    sim.start()
    _drain(q)
    sim._fire_chain(0, sim._clock)  # reward lands; AUX step queued 1 s out
    _send(sim, cmd, 1401)  # disarm or move, then re-arm before the onset elapses
    sim._heap = [e for e in sim._heap if e[2].__name__ == "<lambda>"]  # keep only chain steps
    sim.run_until(sim._clock + 5000)
    assert not aux_events(_drain(q))


def test_queued_onset_shock_survives_an_unrelated_command():
    """Golden negative for the test above: without a disarm the queued shock fires."""
    sim, q = _sim()
    _send(sim, CONFIGURE, 1401, {"cmd": 1481, "probability": 100}, {"cmd": 1477, "delay": 1000})
    sim.start()
    _drain(q)
    sim._fire_chain(0, sim._clock)
    _send(sim, {"cmd": 1484, "seed": 7})
    sim._heap = [e for e in sim._heap if e[2].__name__ == "<lambda>"]
    sim.run_until(sim._clock + 5000)
    assert [m["event"] for m in aux_events(_drain(q))] == ["SHOCK"]


# --- Chain step, setters and pins ----------------------------------------------


@aux_paradigms
def test_aux_setters_patch_the_step_and_keep_the_press_count(paradigm):
    """Duration and onset delay rewrite the AUX step in place: no chain rebuild, so pressCount survives."""
    sim, _ = _sim(paradigm)
    _send(sim, {"cmd": 201, "ratio": 3}, *ARM)
    sim.start()
    sim._triggers[0].press_count = 2
    _send(sim, {"cmd": 1472, "duration": 150}, {"cmd": 1477, "delay": 200})
    assert sim._triggers[0].press_count == 2
    last = sim._chains[0][-1]
    assert (last.target, last.offset, last.param) == ("AUX", 200, 150)


def test_arm_is_refused_when_chain_0_has_no_aux_step():
    sim, q = _sim()
    _send(sim, CONFIGURE)
    sim._chains[0] = [step for step in sim._chains[0] if step.target != "AUX"]
    _drain(q)
    _send(sim, 1401)
    assert _drain(q) == [{
        "level": "006", "device": "AUX", "error_code": "AUX_UNCONFIGURED", "command": 1401,
        "desc": "AUX step missing from the reward chain",
    }]
    assert not sim.aux_armed


@pytest.mark.parametrize("command", [376, 386, 476, 486, 576, 676, 1076, 1376])
def test_other_pin_setters_refuse_the_aux_pin(command):
    sim, q = _sim()
    _send(sim, {"cmd": 1476, "pin": 30})
    _drain(q)
    _send(sim, {"cmd": command, "pin": 30})
    assert _drain(q) == [{
        "level": "006", "device": "AUX", "error_code": "PIN_IN_USE_BY_AUX", "desc": "Pin in use by AUX",
        "command": command, "pin": 30,
    }]
    assert 30 not in sim._pins.values()


@pytest.mark.parametrize("enable", [True, False])
def test_a_test_mode_toggle_drops_a_test_pulse(enable):
    sim, _ = _sim()
    _send(sim, CONFIGURE, 1403)
    assert sim.aux_pulse_end is not None
    _send(sim, {"cmd": 104, "enable": enable})
    assert sim.aux_pulse_end is None


@aux_paradigms
def test_a_test_pulse_before_the_session_never_suppresses_its_rewards(paradigm):
    """The board drops a test pulse at SESSION_START; the simulator's session clock restarts at 0 there too."""
    sim, q = _sim(paradigm)
    _send(sim, *ARM, {"cmd": 1481, "probability": 100})
    sim._clock = 50_000  # where a previous session left the clock
    _send(sim, 1403)
    sim.start()
    _drain(q)
    sim._fire_chain(0, 100)
    assert [m["event"] for m in aux_events(_drain(q))] == ["SHOCK"]

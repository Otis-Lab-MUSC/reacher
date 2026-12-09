"""AUX TTL output (14xx): registry, header parity and the Mega-only exemption."""

from pathlib import Path

import logging
import re
from unittest.mock import Mock, patch

import pytest

from reacher import pin_overrides, schema
from reacher.kernel.commands import COMMAND_REGISTRY, CommandCode, build_command_payload, get_commands_for_paradigm
from reacher.kernel.reacher import REACHER

REPO_ROOT = Path(__file__).resolve().parents[1]
FIRMWARE = REPO_ROOT / "firmware"

# Build plan section 3: code -> (name, payload key)
AUX_CONTRACT = {
    1400: ("AUX_DISARM", None),
    1401: ("AUX_ARM", None),
    1403: ("AUX_TEST", None),
    1472: ("AUX_SET_DURATION", "duration"),
    1477: ("AUX_SET_ONSET_DELAY", "delay"),
    1480: ("AUX_SET_MODE", "mode"),
    1481: ("AUX_SET_PROBABILITY", "probability"),
    1482: ("AUX_SET_BLOCK_K", "k"),
    1483: ("AUX_SET_BLOCK_N", "n"),
    1484: ("AUX_SET_SEED", "seed"),
    1476: ("AUX_SET_PIN", "pin"),
    1485: ("AUX_SET_TEST_FIRE", "enable"),
}

#: The Mega operant sketches that carry the shock output, exactly.
AUX_PARADIGMS = ("fr", "vi", "pr")
NO_AUX_PARADIGMS = ("omission", "pavlovian", "fr_lite", "pr_lite", "vi_lite", "omission_lite")

needs_firmware = pytest.mark.skipif(not FIRMWARE.is_dir(), reason="firmware/ tree absent (wheel-only install)")


@pytest.mark.parametrize("code", sorted(AUX_CONTRACT))
def test_spec_matches_contract(code):
    name, key = AUX_CONTRACT[code]
    spec = COMMAND_REGISTRY[code]
    assert spec.name == name
    assert spec.code == CommandCode[name] == code
    assert spec.payload_key == key
    assert spec.paradigms == list(AUX_PARADIGMS)
    assert spec.requires_cap == "aux"


def test_no_other_command_requires_a_cap():
    gated = {code for code, spec in COMMAND_REGISTRY.items() if spec.requires_cap}
    assert gated == set(AUX_CONTRACT)


@pytest.mark.parametrize("paradigm", NO_AUX_PARADIGMS)
def test_aux_never_offered_outside_fr_vi_pr(paradigm):
    assert not set(AUX_CONTRACT) & set(get_commands_for_paradigm(paradigm))


@pytest.mark.parametrize("paradigm", AUX_PARADIGMS)
def test_aux_offered_by_paradigm(paradigm):
    assert set(AUX_CONTRACT) <= set(get_commands_for_paradigm(paradigm))


def test_test_fire_payload_is_bool():
    assert build_command_payload(1485, 1) == {"cmd": 1485, "enable": True}


def test_pin_aux_is_remappable_as_the_aux_component():
    assert schema.PIN_SYMBOL_TO_COMPONENT["PIN_AUX"] == "aux"
    assert "PIN_AUX" not in schema.FIXED_PINS


@pytest.mark.parametrize(("board", "ok"), [("mega", True), ("uno", False), (None, False)])
def test_aux_pin_is_mega_only(board, ok):
    violation = pin_overrides.validate_pin(1476, 30, board)
    assert (violation is None) is ok
    if not ok:
        assert violation["error"] == "pin_role_violation"
        assert violation["component"] == "aux"
        assert "Mega-only" in violation["reason"]


@pytest.fixture
def reacher():
    with (
        patch("serial.Serial"),
        patch("threading.Thread"),
        patch("os.makedirs"),
        patch("logging.basicConfig"),
        patch.object(logging.FileHandler, "_open", return_value=Mock()),
    ):
        yield REACHER()


def test_aux_unconfigured_error_disarms_the_optimistic_arm(reacher):
    reacher.hardware_settings.append({"device": "AUX", "armed": True})
    reacher.handle_firmware_error({
        "level": "006", "device": "AUX", "error_code": "AUX_UNCONFIGURED",
        "desc": "AUX not configured: set duration (and block N in block mode) first",
    })
    assert next(e for e in reacher.hardware_settings if e["device"] == "AUX")["armed"] is False


def test_mega_only_prefix_is_not_two_photon():
    assert schema.MEGA_ONLY_CMD_PREFIXES == ("AUX_",)
    assert not set(schema.MEGA_ONLY_CMD_PREFIXES) & set(schema.TWO_PHOTON_CMD_PREFIXES)


@needs_firmware
def test_commands_header_holds_all_eleven_codes():
    codes = schema.parse_commands_header(FIRMWARE / "libraries" / "REACHERDevices" / "src" / "Commands.h")
    assert {name: codes.get(name) for name, _ in AUX_CONTRACT.values()} == {
        name: code for code, (name, _) in AUX_CONTRACT.items()
    }


@needs_firmware
def test_pins_header_declares_pin_aux_22():
    assert schema.parse_pins_header(FIRMWARE / "libraries" / "REACHERDevices" / "src" / "Pins.h")["PIN_AUX"] == 22


@needs_firmware
def test_fr_vi_pr_handle_every_aux_command_and_the_rest_none():
    doc = schema.dump(REPO_ROOT)
    sketches = {s["name"]: s for s in doc["firmware"]["sketches"]}
    names = {name for name, _ in AUX_CONTRACT.values()}
    for paradigm in AUX_PARADIGMS:
        assert names <= set(sketches[paradigm]["cmd_refs"]), paradigm
    for other in NO_AUX_PARADIGMS:
        assert not names & set(sketches[other]["cmd_refs"]), other


@needs_firmware
@pytest.mark.parametrize("paradigm", AUX_PARADIGMS)
def test_aux_sketch_contract_strings(paradigm):
    ino = (FIRMWARE / paradigm / f"{paradigm}.ino").read_text()
    assert '\\"caps\\":\\"aux\\"' in ino
    assert "handleAuxCommand(" in ino
    assert "scheduler.RegisterAux(&aux);" in ino
    assert "refusePinTakenByAux(" in ino


@needs_firmware
@pytest.mark.parametrize("paradigm", NO_AUX_PARADIGMS)
def test_other_sketches_carry_no_aux(paradigm):
    ino = (FIRMWARE / paradigm / f"{paradigm}.ino").read_text()
    assert "caps" not in ino
    assert "AuxControl" not in ino


@needs_firmware
def test_shared_aux_module_contract_strings():
    source = (FIRMWARE / "libraries" / "REACHERDevices" / "src" / "AuxControl.cpp").read_text()
    assert "numSteps >= MAX_CHAIN_STEPS" in source
    # Disarm must drop a pulse in flight, not only clear the armed flag.
    disarm = re.search(r"case Cmd::AUX_DISARM:(.*?)break;", source, re.S)
    assert disarm and "aux.ForceOff();" in disarm.group(1)
    assert "ClearPendingFor(DeviceType::AUX)" in disarm.group(1)

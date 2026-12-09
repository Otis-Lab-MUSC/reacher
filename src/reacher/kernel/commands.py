"""Complete command registry mirroring Commands.h in firmware/.

Single source of truth for all serial command codes, their metadata,
and paradigm-specific filtering.
"""

from enum import IntEnum
from dataclasses import dataclass, field
from typing import Dict, List, Optional


class CommandCode(IntEnum):
    """All serial command codes matching reacher-firmware/libraries/REACHERDevices/src/Commands.h."""

    # --- Controller (1xx) ---
    SESSION_END = 100
    SESSION_START = 101
    IDENTIFY = 102
    TEST_CHAIN = 103
    TEST_MODE = 104
    SESSION_PAUSE = 105

    # --- Session Setup (2xx) ---
    SET_RATIO = 201
    SET_PARADIGM = 202
    SET_OMISSION_INTERVAL = 203
    SET_VI_INTERVAL = 204
    SET_PR_STEP = 205

    # Pavlovian parameters (206-219)
    PAV_CS_PLUS_PROB = 206
    PAV_CS_MINUS_PROB = 207
    PAV_CS_PLUS_COUNT = 208
    PAV_CS_MINUS_COUNT = 209
    PAV_CS_PLUS_FREQ = 210
    PAV_CS_MINUS_FREQ = 211
    PAV_COUNTERBALANCE = 212
    PAV_CUE_DURATION = 213
    PAV_TRACE_INTERVAL = 214
    PAV_CONSUMPTION = 215
    PAV_ITI_MEAN = 216
    PAV_ITI_MIN = 217
    PAV_ITI_MAX = 218
    PAV_PULSE_CONFIG = 219

    SET_ACTIVE_PUMP = 221

    # --- Cue (3xx) ---
    CUE_DISARM = 300
    CUE_ARM = 301
    CUE_TEST = 303
    CUE2_DISARM = 310
    CUE2_ARM = 311
    CUE2_TEST = 313
    CUE_SET_FREQUENCY = 371
    CUE_SET_DURATION = 372
    CUE_SET_TRACE = 373  # deprecated
    CUE_SET_PULSE_ON = 374
    CUE_SET_PULSE_OFF = 375
    CUE_SET_PIN = 376
    CUE_SET_ONSET_DELAY = 377  # Cue onset delay from trigger (ms); operant paradigms only
    CUE_SET_LEVER_FILTER = 378  # Per-device lever routing (0=any, 1=RH_only, 2=LH_only)
    CUE2_SET_FREQUENCY = 381
    CUE2_SET_DURATION = 382
    CUE2_SET_PULSE_ON = 384
    CUE2_SET_PULSE_OFF = 385
    CUE2_SET_PIN = 386
    CUE2_SET_ONSET_DELAY = 387  # Cue2 onset delay (stored but cue2 absent from operant chains)
    CUE2_SET_LEVER_FILTER = 388  # Per-device lever routing (0=any, 1=RH_only, 2=LH_only)

    # --- Pump (4xx) ---
    PUMP_DISARM = 400
    PUMP_ARM = 401
    PUMP_TEST = 403
    PUMP2_DISARM = 410
    PUMP2_ARM = 411
    PUMP2_TEST = 413
    PUMP_SET_DURATION = 472
    PUMP_SET_TRACE = 473  # deprecated
    PUMP_SET_PIN = 476
    PUMP_SET_ONSET_DELAY = 477  # Pump onset delay from reward-window start (ms)
    PUMP_SET_LEVER_FILTER = 478  # Per-device lever routing (0=any, 1=RH_only, 2=LH_only)
    PUMP2_SET_DURATION = 482
    PUMP2_SET_PIN = 486
    PUMP2_SET_ONSET_DELAY = 487  # Pump2 onset delay
    PUMP2_SET_LEVER_FILTER = 488  # Per-device lever routing (0=any, 1=RH_only, 2=LH_only)

    # --- Lick Circuit (5xx) ---
    LICK_DISARM = 500
    LICK_ARM = 501
    LICK_SET_PIN = 576

    # --- Laser (6xx) ---
    LASER_DISARM = 600
    LASER_ARM = 601
    LASER_TEST = 603
    LASER_SET_FREQUENCY = 671
    LASER_SET_DURATION = 672
    LASER_SET_ONSET_DELAY = 673
    LASER_SET_PIN = 676
    LASER_MODE_CONTINGENT = 681
    LASER_MODE_INDEPENDENT = 682
    LASER_TRIGGER_RH_ONLY = 684
    LASER_TRIGGER_LH_ONLY = 685
    PAV_LASER_CS_PLUS = 691
    PAV_LASER_CS_MINUS = 692
    PAV_LASER_CS_BOTH = 693
    PAV_LASER_PHASE_REWARD = 694
    PAV_LASER_PHASE_CUE = 695

    # --- Microscope (9xx) ---
    MICROSCOPE_DISARM = 900
    MICROSCOPE_ARM = 901
    MICROSCOPE_TEST = 903
    MICROSCOPE_SET_TRIG_PIN = 976

    # --- SLM (11xx) ---
    SLM_DISARM = 1100
    SLM_ARM = 1101
    # Bookkeeping only — records what the laser should have been doing; not tied to actual LASER control.
    SLM_SET_LASER_FREQUENCY = 1102
    SLM_SET_LASER_DURATION = 1103
    # Timestamp pin is configurable within the PCINT0/PORTB group: pins 10–13 on
    # the Mega 2560 target (8–13 on an UNO). See pin_overrides.MEGA_PCINT0.
    SLM_SET_PIN = 1176

    # --- RH Lever (10xx) ---
    LEVER_RH_DISARM = 1000
    LEVER_RH_ARM = 1001
    LEVER_RH_SET_TIMEOUT = 1074
    LEVER_RH_SET_RATIO = 1075
    LEVER_RH_SET_PIN = 1076
    # 0 = every active press starts the timeout, 1 = reward-triggering
    # press only. Scheduler-wide: 1077 and 1377 write the same flag, exactly as
    # 1074/1374 both write the one timeout interval.
    LEVER_RH_SET_TIMEOUT_MODE = 1077
    LEVER_RH_SET_INACTIVE = 1080
    LEVER_RH_SET_ACTIVE = 1081

    # --- LH Lever (13xx) ---
    LEVER_LH_DISARM = 1300
    LEVER_LH_ARM = 1301
    LEVER_LH_SET_TIMEOUT = 1374
    LEVER_LH_SET_RATIO = 1375
    LEVER_LH_SET_PIN = 1376
    # See LEVER_RH_SET_TIMEOUT_MODE — same scheduler-wide flag, not per-lever.
    LEVER_LH_SET_TIMEOUT_MODE = 1377
    LEVER_LH_SET_INACTIVE = 1380
    LEVER_LH_SET_ACTIVE = 1381

    # --- AUX TTL output (14xx, Mega fr, vi and pr) ---
    AUX_DISARM = 1400
    AUX_ARM = 1401
    AUX_TEST = 1403
    AUX_SET_DURATION = 1472
    AUX_SET_ONSET_DELAY = 1477
    AUX_SET_MODE = 1480
    AUX_SET_PROBABILITY = 1481
    AUX_SET_BLOCK_K = 1482
    AUX_SET_BLOCK_N = 1483
    AUX_SET_SEED = 1484
    AUX_SET_TEST_FIRE = 1485
    AUX_SET_PIN = 1476


# Base paradigms that ship a "_lite" (two-photon-stripped) UNO variant.
# Pavlovian has none: even without Microscope + SLM it overflows the UNO's
# 32256-byte flash budget, so it stays MEGA-only.
LITE_CAPABLE_PARADIGMS = ("fr", "pr", "vi", "omission")
LITE_PARADIGMS = tuple(f"{p}_lite" for p in LITE_CAPABLE_PARADIGMS)

# Paradigm identifiers used throughout the system
PARADIGMS = ("fr", "pr", "vi", "omission", "pavlovian") + LITE_PARADIGMS
ALL_PARADIGMS = list(PARADIGMS)

# Paradigms with two-photon hardware (microscope, SLM) available. "_lite"
# paradigms run on boards (e.g. UNO) that lack that hardware entirely.
NON_LITE_PARADIGMS = [p for p in ALL_PARADIGMS if not p.endswith("_lite")]

# The Mega operant sketches that carry the AUX (shock) output, named exactly:
# never a "_lite" board, and not omission or pavlovian.
AUX_PARADIGMS = ["fr", "vi", "pr"]


def with_lite(*paradigms: str) -> List[str]:
    """Expand base paradigm names to also cover their "_lite" variants.

    A lite board runs the same paradigm on hardware without two-photon sync, so
    it must be offered every command of its base paradigm. Declaring support as
    ``with_lite("fr", "pr")`` keeps the two in step automatically, rather than
    relying on each of the ~26 command specs below to spell out both.
    """
    return list(paradigms) + [f"{p}_lite" for p in paradigms if p in LITE_CAPABLE_PARADIGMS]

SCHEDULE_TO_PARADIGM: Dict[str, str] = {
    "FIXED_RATIO": "fr",
    "PROGRESSIVE_RATIO": "pr",
    "VARIABLE_INTERVAL": "vi",
    "OMISSION": "omission",
    "PAVLOVIAN": "pavlovian",
}


@dataclass
class CommandSpec:
    """Specification for a single serial command."""

    code: CommandCode
    name: str
    description: str
    payload_key: Optional[str] = None
    payload_type: Optional[str] = None  # "int", "bool"
    paradigms: List[str] = field(default_factory=lambda: list(ALL_PARADIGMS))
    deprecated: bool = False
    # IDN ``caps`` token the connected firmware must advertise. A paradigm name
    # alone cannot tell an AUX-capable fr build from an older one.
    requires_cap: Optional[str] = None


# Complete command registry — every command from Commands.h
COMMAND_REGISTRY: Dict[int, CommandSpec] = {
    # --- Controller ---
    100: CommandSpec(
        CommandCode.SESSION_END, "SESSION_END",
        "End the current session",
    ),
    101: CommandSpec(
        CommandCode.SESSION_START, "SESSION_START",
        "Start a new session",
    ),
    102: CommandSpec(
        CommandCode.IDENTIFY, "IDENTIFY",
        "Request firmware identification (*IDN? equivalent)",
    ),
    103: CommandSpec(
        CommandCode.TEST_CHAIN, "TEST_CHAIN",
        "Run full hardware test chain",
    ),
    104: CommandSpec(
        CommandCode.TEST_MODE, "TEST_MODE",
        "Toggle test mode on the controller",
        payload_key="enable", payload_type="bool",
    ),
    105: CommandSpec(
        CommandCode.SESSION_PAUSE, "SESSION_PAUSE",
        "Pause/resume the current session",
        payload_key="paused", payload_type="bool",
    ),

    # --- Session Setup ---
    201: CommandSpec(
        CommandCode.SET_RATIO, "SET_RATIO",
        "Set the fixed/progressive ratio: active presses required per reward. "
        "Scheduler-wide — one value per board, counted across every reinforced "
        "lever, since the press-count trigger carries sourceFilter = NONE. "
        "201, 1075 and 1375 all resolve to the same scheduler.SetRatio() and "
        "the same triggers[0].threshold; last write wins and each write also "
        "resets the accumulated press count. This is the honestly-scoped "
        "spelling of the three — prefer it",
        payload_key="ratio", payload_type="int",
        paradigms=with_lite("fr", "pr"),
    ),
    202: CommandSpec(
        CommandCode.SET_PARADIGM, "SET_PARADIGM",
        "Set the active paradigm",
        payload_key="paradigm", payload_type="int",
    ),
    203: CommandSpec(
        CommandCode.SET_OMISSION_INTERVAL, "SET_OMISSION_INTERVAL",
        "Set omission interval (ms)",
        payload_key="interval", payload_type="int",
        paradigms=with_lite("omission"),
    ),
    204: CommandSpec(
        CommandCode.SET_VI_INTERVAL, "SET_VI_INTERVAL",
        "Set variable interval (ms)",
        payload_key="interval", payload_type="int",
        paradigms=with_lite("vi"),
    ),
    205: CommandSpec(
        CommandCode.SET_PR_STEP, "SET_PR_STEP",
        "Set progressive ratio step size",
        payload_key="step", payload_type="int",
        paradigms=with_lite("pr"),
    ),

    # --- Pavlovian Parameters ---
    206: CommandSpec(
        CommandCode.PAV_CS_PLUS_PROB, "PAV_CS_PLUS_PROB",
        "CS+ probability (0-100)",
        payload_key="probability", payload_type="int",
        paradigms=["pavlovian"],
    ),
    207: CommandSpec(
        CommandCode.PAV_CS_MINUS_PROB, "PAV_CS_MINUS_PROB",
        "CS- probability (0-100)",
        payload_key="probability", payload_type="int",
        paradigms=["pavlovian"],
    ),
    208: CommandSpec(
        CommandCode.PAV_CS_PLUS_COUNT, "PAV_CS_PLUS_COUNT",
        "Number of CS+ trials",
        payload_key="count", payload_type="int",
        paradigms=["pavlovian"],
    ),
    209: CommandSpec(
        CommandCode.PAV_CS_MINUS_COUNT, "PAV_CS_MINUS_COUNT",
        "Number of CS- trials",
        payload_key="count", payload_type="int",
        paradigms=["pavlovian"],
    ),
    210: CommandSpec(
        CommandCode.PAV_CS_PLUS_FREQ, "PAV_CS_PLUS_FREQ",
        "CS+ tone frequency (Hz)",
        payload_key="frequency", payload_type="int",
        paradigms=["pavlovian"],
    ),
    211: CommandSpec(
        CommandCode.PAV_CS_MINUS_FREQ, "PAV_CS_MINUS_FREQ",
        "CS- tone frequency (Hz)",
        payload_key="frequency", payload_type="int",
        paradigms=["pavlovian"],
    ),
    212: CommandSpec(
        CommandCode.PAV_COUNTERBALANCE, "PAV_COUNTERBALANCE",
        "Enable/disable counterbalancing",
        payload_key="counterbalance", payload_type="bool",
        paradigms=["pavlovian"],
    ),
    213: CommandSpec(
        CommandCode.PAV_CUE_DURATION, "PAV_CUE_DURATION",
        "Cue presentation duration (ms)",
        payload_key="duration", payload_type="int",
        paradigms=["pavlovian"],
    ),
    214: CommandSpec(
        CommandCode.PAV_TRACE_INTERVAL, "PAV_TRACE_INTERVAL",
        "Trace interval between CS and US (ms)",
        payload_key="interval", payload_type="int",
        paradigms=["pavlovian"],
    ),
    215: CommandSpec(
        CommandCode.PAV_CONSUMPTION, "PAV_CONSUMPTION",
        "Consumption window duration (ms)",
        payload_key="duration", payload_type="int",
        paradigms=["pavlovian"],
    ),
    216: CommandSpec(
        CommandCode.PAV_ITI_MEAN, "PAV_ITI_MEAN",
        "Mean inter-trial interval (ms)",
        payload_key="iti_mean", payload_type="int",
        paradigms=["pavlovian"],
    ),
    217: CommandSpec(
        CommandCode.PAV_ITI_MIN, "PAV_ITI_MIN",
        "Minimum inter-trial interval (ms)",
        payload_key="iti_min", payload_type="int",
        paradigms=["pavlovian"],
    ),
    218: CommandSpec(
        CommandCode.PAV_ITI_MAX, "PAV_ITI_MAX",
        "Maximum inter-trial interval (ms)",
        payload_key="iti_max", payload_type="int",
        paradigms=["pavlovian"],
    ),
    219: CommandSpec(
        CommandCode.PAV_PULSE_CONFIG, "PAV_PULSE_CONFIG",
        "Pulse configuration for Pavlovian paradigm",
        payload_key="config", payload_type="int",
        paradigms=["pavlovian"],
    ),
    221: CommandSpec(
        CommandCode.SET_ACTIVE_PUMP, "SET_ACTIVE_PUMP",
        "Select which pump fires in the reward chain (pump2=false → primary, pump2=true → secondary)",
        payload_key="pump2", payload_type="bool",
        paradigms=with_lite("fr", "pr", "vi", "omission"),
    ),

    # --- Cue ---
    300: CommandSpec(
        CommandCode.CUE_DISARM, "CUE_DISARM",
        "Disarm primary cue speaker",
    ),
    301: CommandSpec(
        CommandCode.CUE_ARM, "CUE_ARM",
        "Arm primary cue speaker",
    ),
    303: CommandSpec(
        CommandCode.CUE_TEST, "CUE_TEST",
        "Test primary cue speaker",
    ),
    310: CommandSpec(
        CommandCode.CUE2_DISARM, "CUE2_DISARM",
        "Disarm secondary cue speaker",
    ),
    311: CommandSpec(
        CommandCode.CUE2_ARM, "CUE2_ARM",
        "Arm secondary cue speaker",
    ),
    313: CommandSpec(
        CommandCode.CUE2_TEST, "CUE2_TEST",
        "Test secondary cue speaker",
    ),
    371: CommandSpec(
        CommandCode.CUE_SET_FREQUENCY, "CUE_SET_FREQUENCY",
        "Set primary cue frequency (Hz)",
        payload_key="frequency", payload_type="int",
    ),
    372: CommandSpec(
        CommandCode.CUE_SET_DURATION, "CUE_SET_DURATION",
        "Set primary cue duration (ms)",
        payload_key="duration", payload_type="int",
    ),
    373: CommandSpec(
        CommandCode.CUE_SET_TRACE, "CUE_SET_TRACE",
        "Set primary cue trace interval (deprecated)",
        payload_key="interval", payload_type="int",
        deprecated=True,
    ),
    374: CommandSpec(
        CommandCode.CUE_SET_PULSE_ON, "CUE_SET_PULSE_ON",
        "Set CS+ pulse ON duration (ms); 0 = continuous",
        payload_key="pulse_on", payload_type="int",
        paradigms=["pavlovian"],
    ),
    375: CommandSpec(
        CommandCode.CUE_SET_PULSE_OFF, "CUE_SET_PULSE_OFF",
        "Set CS+ pulse OFF duration (ms)",
        payload_key="pulse_off", payload_type="int",
        paradigms=["pavlovian"],
    ),
    381: CommandSpec(
        CommandCode.CUE2_SET_FREQUENCY, "CUE2_SET_FREQUENCY",
        "Set secondary cue frequency (Hz)",
        payload_key="frequency", payload_type="int",
    ),
    382: CommandSpec(
        CommandCode.CUE2_SET_DURATION, "CUE2_SET_DURATION",
        "Set secondary cue duration (ms)",
        payload_key="duration", payload_type="int",
    ),
    384: CommandSpec(
        CommandCode.CUE2_SET_PULSE_ON, "CUE2_SET_PULSE_ON",
        "Set CS- pulse ON duration (ms); 0 = continuous",
        payload_key="pulse_on", payload_type="int",
        paradigms=["pavlovian"],
    ),
    385: CommandSpec(
        CommandCode.CUE2_SET_PULSE_OFF, "CUE2_SET_PULSE_OFF",
        "Set CS- pulse OFF duration (ms)",
        payload_key="pulse_off", payload_type="int",
        paradigms=["pavlovian"],
    ),
    376: CommandSpec(
        CommandCode.CUE_SET_PIN, "CUE_SET_PIN",
        "Reassign the primary cue speaker output pin",
        payload_key="pin", payload_type="int",
    ),
    377: CommandSpec(
        CommandCode.CUE_SET_ONSET_DELAY, "CUE_SET_ONSET_DELAY",
        "Set primary cue onset delay from trigger (ms)",
        payload_key="delay", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi", "omission"),
    ),
    378: CommandSpec(
        CommandCode.CUE_SET_LEVER_FILTER, "CUE_SET_LEVER_FILTER",
        "Set primary cue lever routing filter (0=any, 1=RH_only, 2=LH_only)",
        payload_key="filter", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi", "omission"),
    ),
    386: CommandSpec(
        CommandCode.CUE2_SET_PIN, "CUE2_SET_PIN",
        "Reassign the secondary cue speaker output pin",
        payload_key="pin", payload_type="int",
    ),
    387: CommandSpec(
        CommandCode.CUE2_SET_ONSET_DELAY, "CUE2_SET_ONSET_DELAY",
        "Set secondary cue onset delay (stored; cue2 absent from operant chains)",
        payload_key="delay", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi", "omission"),
    ),
    388: CommandSpec(
        CommandCode.CUE2_SET_LEVER_FILTER, "CUE2_SET_LEVER_FILTER",
        "Set secondary cue lever routing filter (0=any, 1=RH_only, 2=LH_only)",
        payload_key="filter", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi", "omission"),
    ),

    # --- Pump ---
    400: CommandSpec(
        CommandCode.PUMP_DISARM, "PUMP_DISARM",
        "Disarm primary pump",
    ),
    401: CommandSpec(
        CommandCode.PUMP_ARM, "PUMP_ARM",
        "Arm primary pump",
    ),
    403: CommandSpec(
        CommandCode.PUMP_TEST, "PUMP_TEST",
        "Test primary pump",
    ),
    410: CommandSpec(
        CommandCode.PUMP2_DISARM, "PUMP2_DISARM",
        "Disarm secondary pump",
    ),
    411: CommandSpec(
        CommandCode.PUMP2_ARM, "PUMP2_ARM",
        "Arm secondary pump",
    ),
    413: CommandSpec(
        CommandCode.PUMP2_TEST, "PUMP2_TEST",
        "Test secondary pump",
    ),
    472: CommandSpec(
        CommandCode.PUMP_SET_DURATION, "PUMP_SET_DURATION",
        "Set primary pump duration (ms)",
        payload_key="duration", payload_type="int",
    ),
    473: CommandSpec(
        CommandCode.PUMP_SET_TRACE, "PUMP_SET_TRACE",
        "Set primary pump trace interval (deprecated)",
        payload_key="interval", payload_type="int",
        deprecated=True,
    ),
    482: CommandSpec(
        CommandCode.PUMP2_SET_DURATION, "PUMP2_SET_DURATION",
        "Set secondary pump duration (ms)",
        payload_key="duration", payload_type="int",
    ),
    476: CommandSpec(
        CommandCode.PUMP_SET_PIN, "PUMP_SET_PIN",
        "Reassign the primary pump output pin",
        payload_key="pin", payload_type="int",
    ),
    477: CommandSpec(
        CommandCode.PUMP_SET_ONSET_DELAY, "PUMP_SET_ONSET_DELAY",
        "Set primary pump onset delay from reward-window start (ms)",
        payload_key="delay", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi", "omission"),
    ),
    478: CommandSpec(
        CommandCode.PUMP_SET_LEVER_FILTER, "PUMP_SET_LEVER_FILTER",
        "Set primary pump lever routing filter (0=any, 1=RH_only, 2=LH_only)",
        payload_key="filter", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi", "omission"),
    ),
    486: CommandSpec(
        CommandCode.PUMP2_SET_PIN, "PUMP2_SET_PIN",
        "Reassign the secondary pump output pin",
        payload_key="pin", payload_type="int",
    ),
    487: CommandSpec(
        CommandCode.PUMP2_SET_ONSET_DELAY, "PUMP2_SET_ONSET_DELAY",
        "Set secondary pump onset delay from reward-window start (ms)",
        payload_key="delay", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi", "omission"),
    ),
    488: CommandSpec(
        CommandCode.PUMP2_SET_LEVER_FILTER, "PUMP2_SET_LEVER_FILTER",
        "Set secondary pump lever routing filter (0=any, 1=RH_only, 2=LH_only)",
        payload_key="filter", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi", "omission"),
    ),

    # --- Lick Circuit ---
    500: CommandSpec(
        CommandCode.LICK_DISARM, "LICK_DISARM",
        "Disarm lick detection circuit",
    ),
    501: CommandSpec(
        CommandCode.LICK_ARM, "LICK_ARM",
        "Arm lick detection circuit",
    ),
    576: CommandSpec(
        CommandCode.LICK_SET_PIN, "LICK_SET_PIN",
        "Reassign the lick detection circuit input pin",
        payload_key="pin", payload_type="int",
    ),

    # --- Laser ---
    600: CommandSpec(
        CommandCode.LASER_DISARM, "LASER_DISARM",
        "Disarm optogenetic laser",
        paradigms=with_lite("fr", "pr", "vi", "omission", "pavlovian"),
    ),
    601: CommandSpec(
        CommandCode.LASER_ARM, "LASER_ARM",
        "Arm optogenetic laser",
        paradigms=with_lite("fr", "pr", "vi", "omission", "pavlovian"),
    ),
    603: CommandSpec(
        CommandCode.LASER_TEST, "LASER_TEST",
        "Test optogenetic laser",
        paradigms=with_lite("fr", "pr", "vi", "omission", "pavlovian"),
    ),
    671: CommandSpec(
        CommandCode.LASER_SET_FREQUENCY, "LASER_SET_FREQUENCY",
        "Set laser frequency (Hz)",
        payload_key="frequency", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi", "omission", "pavlovian"),
    ),
    672: CommandSpec(
        CommandCode.LASER_SET_DURATION, "LASER_SET_DURATION",
        "Set laser pulse duration (ms)",
        payload_key="duration", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi", "omission", "pavlovian"),
    ),
    673: CommandSpec(
        CommandCode.LASER_SET_ONSET_DELAY, "LASER_SET_ONSET_DELAY",
        "Set laser onset delay (ms) from trigger onset",
        payload_key="delay", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi", "omission", "pavlovian"),
    ),
    681: CommandSpec(
        CommandCode.LASER_MODE_CONTINGENT, "LASER_MODE_CONTINGENT",
        "Set laser to contingent mode (triggered by lever press)",
        paradigms=with_lite("fr", "pr", "vi", "omission", "pavlovian"),
    ),
    682: CommandSpec(
        CommandCode.LASER_MODE_INDEPENDENT, "LASER_MODE_INDEPENDENT",
        "Set laser to independent mode (free-running)",
        paradigms=with_lite("fr", "pr", "vi", "omission", "pavlovian"),
    ),
    684: CommandSpec(
        CommandCode.LASER_TRIGGER_RH_ONLY, "LASER_TRIGGER_RH_ONLY",
        "Set laser to RH-lever-only mode (fires on RH press, no cue, no pump)",
        paradigms=with_lite("fr", "pr", "vi", "omission"),
    ),
    685: CommandSpec(
        CommandCode.LASER_TRIGGER_LH_ONLY, "LASER_TRIGGER_LH_ONLY",
        "Set laser to LH-lever-only mode (fires on LH press, no cue, no pump)",
        paradigms=with_lite("fr", "pr", "vi", "omission"),
    ),
    676: CommandSpec(
        CommandCode.LASER_SET_PIN, "LASER_SET_PIN",
        "Reassign the laser PWM output pin",
        payload_key="pin", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi", "omission", "pavlovian"),
    ),
    691: CommandSpec(
        CommandCode.PAV_LASER_CS_PLUS, "PAV_LASER_CS_PLUS",
        "Set Pavlovian laser to CS+ trials only",
        paradigms=["pavlovian"],
    ),
    692: CommandSpec(
        CommandCode.PAV_LASER_CS_MINUS, "PAV_LASER_CS_MINUS",
        "Set Pavlovian laser to CS- trials only",
        paradigms=["pavlovian"],
    ),
    693: CommandSpec(
        CommandCode.PAV_LASER_CS_BOTH, "PAV_LASER_CS_BOTH",
        "Set Pavlovian laser to both trial types",
        paradigms=["pavlovian"],
    ),
    694: CommandSpec(
        CommandCode.PAV_LASER_PHASE_REWARD, "PAV_LASER_PHASE_REWARD",
        "Set Pavlovian laser to fire during reward phase",
        paradigms=["pavlovian"],
    ),
    695: CommandSpec(
        CommandCode.PAV_LASER_PHASE_CUE, "PAV_LASER_PHASE_CUE",
        "Set Pavlovian laser to fire during cue phase",
        paradigms=["pavlovian"],
    ),

    # --- Microscope --- (absent on "_lite" boards — no two-photon hardware)
    900: CommandSpec(
        CommandCode.MICROSCOPE_DISARM, "MICROSCOPE_DISARM",
        "Disarm microscope sync",
        paradigms=NON_LITE_PARADIGMS,
    ),
    901: CommandSpec(
        CommandCode.MICROSCOPE_ARM, "MICROSCOPE_ARM",
        "Arm microscope sync",
        paradigms=NON_LITE_PARADIGMS,
    ),
    903: CommandSpec(
        CommandCode.MICROSCOPE_TEST, "MICROSCOPE_TEST",
        "Test microscope sync",
        paradigms=NON_LITE_PARADIGMS,
    ),
    976: CommandSpec(
        CommandCode.MICROSCOPE_SET_TRIG_PIN, "MICROSCOPE_SET_TRIG_PIN",
        "Reassign the microscope trigger output pin (timestamp pin is fixed)",
        payload_key="pin", payload_type="int",
        paradigms=NON_LITE_PARADIGMS,
    ),

    # --- RH Lever ---
    1000: CommandSpec(
        CommandCode.LEVER_RH_DISARM, "LEVER_RH_DISARM",
        "Disarm right-hand lever",
    ),
    1001: CommandSpec(
        CommandCode.LEVER_RH_ARM, "LEVER_RH_ARM",
        "Arm right-hand lever",
    ),
    1074: CommandSpec(
        CommandCode.LEVER_RH_SET_TIMEOUT, "LEVER_RH_SET_TIMEOUT",
        "Set the post-reward lever timeout (ms). Despite the name this is NOT "
        "per-lever: 1074 and 1374 both write the one scheduler timeout interval "
        "(TIMEOUT_INTERVAL via Scheduler::SetTimeoutInterval, which also rewrites "
        "the chain's SET_TIMEOUT step), so last write wins — sending 1074 then "
        "1374 leaves 1374's value live for both levers. Send exactly one of "
        "1074/1374",
        payload_key="timeout", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi", "omission"),
    ),
    1075: CommandSpec(
        CommandCode.LEVER_RH_SET_RATIO, "LEVER_RH_SET_RATIO",
        "Set the reinforcement ratio. Despite the name this is NOT per-lever: "
        "1075, 1375 and 201 all call the same scheduler.SetRatio() and write "
        "the one triggers[0].threshold, exactly as 1074/1374 both write the one "
        "timeout interval and 1077/1377 the one timeout mode. Firmware ACKs the "
        "requested value under a per-lever device name without reading back "
        "scheduler state, so a wrong value is accepted rather than rejected — "
        "see schema.KNOWN_FIRMWARE_GAPS['LEVER_RH_SET_RATIO']. Send 201 instead",
        payload_key="ratio", payload_type="int",
        paradigms=with_lite("fr", "pr"),
    ),
    1077: CommandSpec(
        CommandCode.LEVER_RH_SET_TIMEOUT_MODE, "LEVER_RH_SET_TIMEOUT_MODE",
        "Set when the lever timeout starts: 0 = every active press (legacy default), "
        "1 = reward-triggering press only. Scheduler-wide, not per-lever — 1077 and "
        "1377 write the same flag (Scheduler::SetTimeoutMode) and last write wins, "
        "exactly as 1074/1374 do for the timeout interval. Send exactly one of "
        "1077/1377",
        payload_key="timeout_mode", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi"),
    ),
    1080: CommandSpec(
        CommandCode.LEVER_RH_SET_INACTIVE, "LEVER_RH_SET_INACTIVE",
        "Set right-hand lever to inactive",
    ),
    1081: CommandSpec(
        CommandCode.LEVER_RH_SET_ACTIVE, "LEVER_RH_SET_ACTIVE",
        "Set right-hand lever to active",
    ),
    1076: CommandSpec(
        CommandCode.LEVER_RH_SET_PIN, "LEVER_RH_SET_PIN",
        "Reassign the right-hand lever input pin",
        payload_key="pin", payload_type="int",
    ),

    # --- LH Lever ---
    1300: CommandSpec(
        CommandCode.LEVER_LH_DISARM, "LEVER_LH_DISARM",
        "Disarm left-hand lever",
    ),
    1301: CommandSpec(
        CommandCode.LEVER_LH_ARM, "LEVER_LH_ARM",
        "Arm left-hand lever",
    ),
    1374: CommandSpec(
        CommandCode.LEVER_LH_SET_TIMEOUT, "LEVER_LH_SET_TIMEOUT",
        "Set the post-reward lever timeout (ms). Despite the name this is NOT "
        "per-lever: 1374 and 1074 both write the one scheduler timeout interval "
        "(TIMEOUT_INTERVAL via Scheduler::SetTimeoutInterval, which also rewrites "
        "the chain's SET_TIMEOUT step), so last write wins — sending 1074 then "
        "1374 leaves 1374's value live for both levers. Send exactly one of "
        "1074/1374",
        payload_key="timeout", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi", "omission"),
    ),
    1375: CommandSpec(
        CommandCode.LEVER_LH_SET_RATIO, "LEVER_LH_SET_RATIO",
        "Set the reinforcement ratio. Despite the name this is NOT per-lever: "
        "1375, 1075 and 201 all call the same scheduler.SetRatio() and write "
        "the one triggers[0].threshold, exactly as 1074/1374 both write the one "
        "timeout interval and 1077/1377 the one timeout mode. Firmware ACKs the "
        "requested value under a per-lever device name without reading back "
        "scheduler state, so a wrong value is accepted rather than rejected — "
        "see schema.KNOWN_FIRMWARE_GAPS['LEVER_LH_SET_RATIO']. Send 201 instead",
        payload_key="ratio", payload_type="int",
        paradigms=with_lite("fr", "pr"),
    ),
    1377: CommandSpec(
        CommandCode.LEVER_LH_SET_TIMEOUT_MODE, "LEVER_LH_SET_TIMEOUT_MODE",
        "Set when the lever timeout starts: 0 = every active press (legacy default), "
        "1 = reward-triggering press only. Scheduler-wide, not per-lever — 1077 and "
        "1377 write the same flag (Scheduler::SetTimeoutMode) and last write wins, "
        "exactly as 1074/1374 do for the timeout interval. Send exactly one of "
        "1077/1377",
        payload_key="timeout_mode", payload_type="int",
        paradigms=with_lite("fr", "pr", "vi"),
    ),
    1380: CommandSpec(
        CommandCode.LEVER_LH_SET_INACTIVE, "LEVER_LH_SET_INACTIVE",
        "Set left-hand lever to inactive",
    ),
    1381: CommandSpec(
        CommandCode.LEVER_LH_SET_ACTIVE, "LEVER_LH_SET_ACTIVE",
        "Set left-hand lever to active",
    ),
    1376: CommandSpec(
        CommandCode.LEVER_LH_SET_PIN, "LEVER_LH_SET_PIN",
        "Reassign the left-hand lever input pin",
        payload_key="pin", payload_type="int",
    ),

    # --- SLM (11xx) --- (absent on "_lite" boards — no two-photon hardware)
    1100: CommandSpec(
        CommandCode.SLM_DISARM, "SLM_DISARM",
        "Disarm the SLM timestamp plugin",
        paradigms=NON_LITE_PARADIGMS,
    ),
    1101: CommandSpec(
        CommandCode.SLM_ARM, "SLM_ARM",
        "Arm the SLM timestamp plugin",
        paradigms=NON_LITE_PARADIGMS,
    ),
    1102: CommandSpec(
        CommandCode.SLM_SET_LASER_FREQUENCY, "SLM_SET_LASER_FREQUENCY",
        "Record the laser frequency (Hz) the SLM sync should correspond to (bookkeeping only)",
        payload_key="frequency", payload_type="int",
        paradigms=NON_LITE_PARADIGMS,
    ),
    1103: CommandSpec(
        CommandCode.SLM_SET_LASER_DURATION, "SLM_SET_LASER_DURATION",
        "Record the laser duration (ms) the SLM sync should correspond to (bookkeeping only)",
        payload_key="duration", payload_type="int",
        paradigms=NON_LITE_PARADIGMS,
    ),
    1176: CommandSpec(
        CommandCode.SLM_SET_PIN, "SLM_SET_PIN",
        "Reassign the SLM timestamp input pin (PCINT0/PORTB group — pins 10–13 on the Mega, 8–13 on the UNO)",
        payload_key="pin", payload_type="int",
        paradigms=NON_LITE_PARADIGMS,
    ),

    # --- AUX TTL output (14xx) --- (Mega fr, vi and pr; never on "_lite" boards)
    1400: CommandSpec(
        CommandCode.AUX_DISARM, "AUX_DISARM",
        "Disarm the AUX TTL output and force it LOW",
        paradigms=AUX_PARADIGMS, requires_cap="aux",
    ),
    1401: CommandSpec(
        CommandCode.AUX_ARM, "AUX_ARM",
        "Arm the AUX TTL output (tail shock on rewarded presses)",
        paradigms=AUX_PARADIGMS, requires_cap="aux",
    ),
    1403: CommandSpec(
        CommandCode.AUX_TEST, "AUX_TEST",
        "Fire one AUX pulse now, armed or not",
        paradigms=AUX_PARADIGMS, requires_cap="aux",
    ),
    1472: CommandSpec(
        CommandCode.AUX_SET_DURATION, "AUX_SET_DURATION",
        "Set the AUX pulse width (ms, 1-5000)",
        payload_key="duration", payload_type="int",
        paradigms=AUX_PARADIGMS, requires_cap="aux",
    ),
    1477: CommandSpec(
        CommandCode.AUX_SET_ONSET_DELAY, "AUX_SET_ONSET_DELAY",
        "Set the AUX onset delay from the rewarded press (ms)",
        payload_key="delay", payload_type="int",
        paradigms=AUX_PARADIGMS, requires_cap="aux",
    ),
    1480: CommandSpec(
        CommandCode.AUX_SET_MODE, "AUX_SET_MODE",
        "Set the AUX draw mode (0 = independent, 1 = block)",
        payload_key="mode", payload_type="int",
        paradigms=AUX_PARADIGMS, requires_cap="aux",
    ),
    1481: CommandSpec(
        CommandCode.AUX_SET_PROBABILITY, "AUX_SET_PROBABILITY",
        "Set the AUX shock probability per reward (0-100, independent mode)",
        payload_key="probability", payload_type="int",
        paradigms=AUX_PARADIGMS, requires_cap="aux",
    ),
    1482: CommandSpec(
        CommandCode.AUX_SET_BLOCK_K, "AUX_SET_BLOCK_K",
        "Set shocks per block (k, clamped to 0..n; restarts the block)",
        payload_key="k", payload_type="int",
        paradigms=AUX_PARADIGMS, requires_cap="aux",
    ),
    1483: CommandSpec(
        CommandCode.AUX_SET_BLOCK_N, "AUX_SET_BLOCK_N",
        "Set rewards per block (n, 1-100; restarts the block)",
        payload_key="n", payload_type="int",
        paradigms=AUX_PARADIGMS, requires_cap="aux",
    ),
    1484: CommandSpec(
        CommandCode.AUX_SET_SEED, "AUX_SET_SEED",
        "Set the AUX PRNG seed (0 = auto at session start)",
        payload_key="seed", payload_type="int",
        paradigms=AUX_PARADIGMS, requires_cap="aux",
    ),
    1485: CommandSpec(
        CommandCode.AUX_SET_TEST_FIRE, "AUX_SET_TEST_FIRE",
        "Allow AUX pulses in test mode and TEST_CHAIN (default off)",
        payload_key="enable", payload_type="bool",
        paradigms=AUX_PARADIGMS, requires_cap="aux",
    ),
    1476: CommandSpec(
        CommandCode.AUX_SET_PIN, "AUX_SET_PIN",
        "Move the AUX shock output to another pin (drops any pulse first)",
        payload_key="pin", payload_type="int",
        paradigms=AUX_PARADIGMS, requires_cap="aux",
    ),
}


def get_commands_for_paradigm(paradigm: str) -> Dict[int, CommandSpec]:
    """Return only the commands applicable to a given paradigm."""
    paradigm = paradigm.lower()
    return {
        code: spec
        for code, spec in COMMAND_REGISTRY.items()
        if paradigm in spec.paradigms and not spec.deprecated
    }


def build_command_payload(code: int, value=None) -> dict:
    """Build a JSON-serializable command dict for sending over serial.

    Returns e.g. {"cmd": 371, "frequency": 8000} or {"cmd": 101}.
    """
    spec = COMMAND_REGISTRY.get(code)
    if spec is None:
        raise ValueError(f"Unknown command code: {code}")
    payload = {"cmd": code}
    if value is not None and spec.payload_key is not None:
        if spec.payload_type == "bool":
            payload[spec.payload_key] = bool(value)
        else:
            payload[spec.payload_key] = value
    return payload

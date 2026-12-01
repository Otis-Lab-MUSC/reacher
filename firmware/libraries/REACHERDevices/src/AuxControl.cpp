/**
 * @file AuxControl.cpp
 * @brief Shared AUX command handling and reward-chain wiring for the Mega sketches.
 */

#include "AuxControl.h"

#if defined(__AVR_ATmega2560__)

#include "Commands.h"
#include "Device.h"

/// Pin 13 drives the onboard LED (see Pins.h), so it is never a valid AUX output.
static constexpr uint8_t PIN_ONBOARD_LED = 13;

static void auxUnconfiguredError(int command, const __FlashStringHelper* desc) {
  Serial.print(F("{\"level\":\"006\",\"device\":\"AUX\",\"error_code\":\"AUX_UNCONFIGURED\",\"command\":"));
  Serial.print(command);
  Serial.print(F(",\"desc\":\""));
  Serial.print(desc);
  Serial.println(F("\"}"));
}

static void auxUnconfiguredError(int command) {
  auxUnconfiguredError(command, F("AUX not configured: set duration (and block N in block mode) first"));
}

static Action* findAuxStep(Scheduler& sched) {
  Chain* c0 = sched.GetChain(0);
  for (uint8_t i = 0; c0 && i < c0->numSteps; i++) {
    Action& a = c0->steps[i];
    if (a.type == ActionType::ACTIVATE_DEVICE && a.target == DeviceType::AUX) return &a;
  }
  return nullptr;
}

/// Rewrite the AUX step's timing from the device, leaving the rest of the chain alone.
static void patchAuxStep(Scheduler& sched, const Aux& aux) {
  Action* a = findAuxStep(sched);
  if (!a) return;
  a->offsetMs = aux.OnsetDelay();
  a->param = aux.Duration();
}

bool appendAuxStep(Scheduler& sched, const Aux& aux) {
  Chain* c0 = sched.GetChain(0);
  if (!c0 || c0->numSteps >= MAX_CHAIN_STEPS) return false;
  Action& a = c0->steps[c0->numSteps++];
  a.type = ActionType::ACTIVATE_DEVICE;
  a.target = DeviceType::AUX;
  a.sourceFilter = DeviceType::NONE;
  a.offsetMs = aux.OnsetDelay();
  a.param = aux.Duration();
  return true;
}

bool hasAuxStep(Scheduler& sched) {
  return findAuxStep(sched) != nullptr;
}

bool auxPinConflicts(uint8_t pin, const int8_t* taken, uint8_t count) {
  if (pin == PIN_ONBOARD_LED) return true;
  for (uint8_t i = 0; i < count; i++) {
    if (taken[i] == (int8_t)pin) return true;
  }
  return false;
}

static void setAuxPin(Scheduler& sched, Aux& aux, JsonDocument& json, const int8_t* taken, uint8_t count) {
  uint32_t p = json["pin"] | 22;
  if (p < 2) p = 2;
  if (p > 53) p = 53;
  if (auxPinConflicts(p, taken, count)) {
    Serial.print(F("{\"level\":\"006\",\"device\":\"AUX\",\"error_code\":\"AUX_PIN_CONFLICT\",\"desc\":\"AUX pin in use by another device\",\"command\":1476,\"pin\":"));
    Serial.print(p);
    Serial.println('}');
    return;
  }
  sched.ClearPendingFor(DeviceType::AUX);
  aux.SetPin((int8_t)p);
}

bool handleAuxCommand(Scheduler& sched, Aux& aux, int command, JsonDocument& json,
                      const int8_t* taken, uint8_t count) {
  // Setters ack the effective (clamped) value.
  switch (command) {
    case Cmd::AUX_ARM:
      if (!aux.Configured()) { auxUnconfiguredError(command); break; }
      // Armed without the step, a reward would never reach the shock: refuse loudly.
      if (!hasAuxStep(sched)) { auxUnconfiguredError(command, F("AUX step missing from the reward chain")); break; }
      sched.ClearPendingFor(DeviceType::AUX);
      aux.ArmToggle(true); break;
    case Cmd::AUX_DISARM:  // drop a pulse in flight and any queued onset
      sched.ClearPendingFor(DeviceType::AUX);
      aux.ForceOff(); aux.ArmToggle(false); break;
    case Cmd::AUX_TEST:
      if (!aux.Configured()) { auxUnconfiguredError(command); break; }
      // A test shock in a session (paused too) would reach the animal with no SHOCK event in the data.
      if (sched.IsSessionActive()) {
        Serial.println(F("{\"level\":\"006\",\"device\":\"AUX\",\"error_code\":\"AUX_SESSION_ACTIVE\",\"command\":1403,\"desc\":\"Session running: test refused\"}"));
        break;
      }
      // A test inside a pulse or its low gap would lengthen the shock or run two into one.
      if (aux.PulseActive(millis())) {
        Serial.println(F("{\"level\":\"006\",\"device\":\"AUX\",\"error_code\":\"AUX_PULSE_ACTIVE\",\"command\":1403,\"desc\":\"AUX pulse in progress: test refused\"}"));
        break;
      }
      aux.Test(millis());
      logParamChange(F("AUX_1"), F("test"), F("FIRED")); break;
    case Cmd::AUX_SET_DURATION:
      aux.SetDuration((uint32_t)json["duration"]); patchAuxStep(sched, aux);
      logParamChange(F("AUX"), F("duration"), aux.Duration()); break;
    case Cmd::AUX_SET_ONSET_DELAY:
      aux.SetOnsetDelay((uint32_t)json["delay"]); patchAuxStep(sched, aux);
      logParamChange(F("AUX"), F("onset_delay"), aux.OnsetDelay()); break;
    case Cmd::AUX_SET_PIN:
      setAuxPin(sched, aux, json, taken, count); break;
    case Cmd::AUX_SET_MODE:
      aux.SetMode((uint32_t)json["mode"]);
      logParamChange(F("AUX"), F("mode"), (uint32_t)aux.Mode()); break;
    case Cmd::AUX_SET_PROBABILITY:
      aux.SetProbability((uint32_t)json["probability"]);
      logParamChange(F("AUX"), F("probability"), (uint32_t)aux.Probability()); break;
    case Cmd::AUX_SET_BLOCK_K:
      aux.SetBlockK((uint32_t)json["k"]);
      logParamChange(F("AUX"), F("block_k"), (uint32_t)aux.BlockK()); break;
    case Cmd::AUX_SET_BLOCK_N:
      if (aux.SetBlockN((uint32_t)json["n"])) {
        logParamChange(F("AUX"), F("block_k"), (uint32_t)aux.BlockK());
      }
      logParamChange(F("AUX"), F("block_n"), (uint32_t)aux.BlockN()); break;
    case Cmd::AUX_SET_SEED:
      aux.SetSeed((uint32_t)json["seed"]);
      logParamChange(F("AUX"), F("seed"), aux.Seed()); break;
    case Cmd::AUX_SET_TEST_FIRE: {
      bool enable = json["enable"] | false;
      aux.SetTestFire(enable);
      logParamChange(F("AUX"), F("test_fire"), aux.TestFire()); break;
    }
    default:
      return false;
  }
  return true;
}

/// The pin a setter asks for, clamped the way its own handler clamps it.
static uint32_t requestedPin(int command, JsonDocument& json) {
  if (command == Cmd::SLM_SET_PIN) {
    int req = json["pin"] | 11;
    if (req < 0) req = 0;
    if (req > 127) req = 127;
    return (uint32_t)req;
  }
  uint32_t p = json["pin"] | (uint32_t)2;
  if (p < 2) p = 2;
  if (p > 53) p = 53;
  return p;
}

static bool isPinSetter(int command) {
  switch (command) {
    case Cmd::CUE_SET_PIN: case Cmd::CUE2_SET_PIN: case Cmd::PUMP_SET_PIN: case Cmd::PUMP2_SET_PIN:
    case Cmd::LICK_SET_PIN: case Cmd::LASER_SET_PIN: case Cmd::MICROSCOPE_SET_TRIG_PIN:
    case Cmd::LEVER_RH_SET_PIN: case Cmd::LEVER_LH_SET_PIN: case Cmd::SLM_SET_PIN:
      return true;
    default:
      return false;
  }
}

bool refusePinTakenByAux(const Aux& aux, int command, JsonDocument& json) {
  if (!isPinSetter(command)) return false;
  uint32_t p = requestedPin(command, json);
  if (p != (uint32_t)aux.Pin()) return false;
  Serial.print(F("{\"level\":\"006\",\"device\":\"AUX\",\"error_code\":\"PIN_IN_USE_BY_AUX\",\"desc\":\"Pin in use by AUX\",\"command\":"));
  Serial.print(command);
  Serial.print(F(",\"pin\":"));
  Serial.print(p);
  Serial.println('}');
  return true;
}

void auxIdentify(Aux& aux, bool sessionActive) {
  aux.ForceOff();
  if (sessionActive) return;
  aux.ArmToggle(false);
  aux.SetTestFire(false);
}

void auxSessionDrained(Aux& aux) {
  aux.ArmToggle(false);  // AUX is not in DeviceSet
  aux.SetTestFire(false);  // the test-fire opt-in never outlives the session it was given for
}

#endif // __AVR_ATmega2560__

/**
 * @file AuxControl.h
 * @brief The AUX (shock) wiring the Mega operant sketches share: the 14xx
 *        commands, the pin-conflict check and the AUX step of reward chain 0.
 * @ingroup output_devices
 *
 * Each sketch keeps the calls into this module visible in its own session,
 * pause and IDENTIFY code, and passes in its other devices' pins, so the module
 * reads no sketch globals.
 */

#ifndef AUX_CONTROL_H
#define AUX_CONTROL_H

#include <Arduino.h>

#if defined(__AVR_ATmega2560__)

#include <ArduinoJson.h>
#include "AuxOutput.h"
#include "Scheduler.h"

/// @brief Append the AUX step as the last step of reward chain 0.
///
/// Call it after the sketch's configureXxx() and its offset patch, which reset
/// the chain, so the step always lands last and the fixed indices before it are
/// untouched.
/// @return false when chain 0 is full and the step could not be added
bool appendAuxStep(Scheduler& sched, const Aux& aux);

/// @brief True when reward chain 0 holds an AUX step. AUX_ARM is refused without one.
bool hasAuxStep(Scheduler& sched);

/// @brief True if @p pin is pin 13 (the onboard LED) or one of the @p count pins in @p taken.
bool auxPinConflicts(uint8_t pin, const int8_t* taken, uint8_t count);

/// @brief Handle one AUX command (14xx).
///
/// Duration and onset delay rewrite the AUX step in place rather than rebuild
/// the chain, which would zero the press count of an FR or PR session.
/// @param taken The pins of every other device on the board, for the AUX_SET_PIN check
/// @return false if @p command is not an AUX command
bool handleAuxCommand(Scheduler& sched, Aux& aux, int command, JsonDocument& json,
                      const int8_t* taken, uint8_t count);

/// @brief Refuse a pin setter (x76, SLM_SET_PIN) that asks for the AUX pin.
/// @return true if the command was refused (a level-006 line went out) and must not run
bool refusePinTakenByAux(const Aux& aux, int command, JsonDocument& json);

/// @brief IDENTIFY: drop any pulse, and between sessions disarm and clear test-fire.
void auxIdentify(Aux& aux, bool sessionActive);

/// @brief The post-session drain: disarm, and end the test-fire opt-in with the session.
void auxSessionDrained(Aux& aux);

#endif // __AVR_ATmega2560__

#endif // AUX_CONTROL_H

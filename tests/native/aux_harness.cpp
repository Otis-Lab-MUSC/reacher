// Runs a Mega sketch that carries the AUX output (fr, vi, pr) on the host
// against tests/native/arduino_stub, and reports what the AUX pin did.
//
// Built by tests/test_aux_firmware.py with -DSKETCH='"<path>/<sketch>.ino"'.
//
// Usage: aux_harness <script-file>
//
// Script lines (t is the loop() tick, counted from 1 after setup()):
//   cmd <t> <json>        send the command before the loop() of tick t
//   press <t> <ms>        the RH lever closes at t and opens ms later
//   watch <pin>           also record HIGH runs on this pin (22 is always watched)
//   drop_aux <t>          remove every AUX step from reward chain 0 before tick t
//   full_append <t>       fill chain 0 to MAX_CHAIN_STEPS without an AUX step,
//                         then call appendAuxStep() and report what it returned
//   end <t>               the last tick to run
//
// Output: the sketch's serial bytes, then
//   "#chain <t> steps=<n> aux_at=<i,...> c1_aux=<n>" after every tick that took a command,
//   "#append ok=<0|1> steps=<n>" for each full_append,
//   "#high <pin> <from> <to>" for every run of ticks the pin was HIGH (to is the first LOW tick).

#include "Arduino.h"
#include SKETCH

#include <cstdio>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

namespace {

struct Timed { uint32_t at; std::string json; };
struct Press { uint32_t from, to; };
struct Run { int pin; uint32_t from, to; };

std::vector<Timed> commands;
std::vector<Press> presses;
std::vector<int> watched = {PIN_AUX};
std::vector<uint32_t> drops;
std::vector<uint32_t> fullAppends;
std::string notes;

int countAuxSteps(const Chain* c) {
  int n = 0;
  for (uint8_t i = 0; c && i < c->numSteps; i++)
    if (c->steps[i].type == ActionType::ACTIVATE_DEVICE && c->steps[i].target == DeviceType::AUX) n++;
  return n;
}

void reportChain(uint32_t t) {
  const Chain* c0 = scheduler.GetChain(0);
  std::string at;
  for (uint8_t i = 0; i < c0->numSteps; i++) {
    if (c0->steps[i].type == ActionType::ACTIVATE_DEVICE && c0->steps[i].target == DeviceType::AUX) {
      if (!at.empty()) at += ",";
      at += std::to_string(i);
    }
  }
  char buf[160];
  snprintf(buf, sizeof buf, "#chain %lu steps=%u aux_at=%s c1_aux=%d\n", (unsigned long)t, c0->numSteps,
           at.empty() ? "-" : at.c_str(), countAuxSteps(scheduler.GetChain(1)));
  notes += buf;
}

void dropAuxSteps() {
  Chain* c0 = scheduler.GetChain(0);
  uint8_t kept = 0;
  for (uint8_t i = 0; i < c0->numSteps; i++)
    if (!(c0->steps[i].type == ActionType::ACTIVATE_DEVICE && c0->steps[i].target == DeviceType::AUX))
      c0->steps[kept++] = c0->steps[i];
  c0->numSteps = kept;
}

void fullAppend() {
  dropAuxSteps();
  Chain* c0 = scheduler.GetChain(0);
  while (c0->numSteps < MAX_CHAIN_STEPS) {
    Action& a = c0->steps[c0->numSteps++];
    a.type = ActionType::NONE;
    a.target = DeviceType::NONE;
    a.sourceFilter = DeviceType::NONE;
    a.offsetMs = 0;
    a.param = 0;
  }
  bool ok = appendAuxStep(scheduler, aux);
  char buf[64];
  snprintf(buf, sizeof buf, "#append ok=%d steps=%u\n", ok ? 1 : 0, c0->numSteps);
  notes += buf;
}

}  // namespace

int main(int argc, char** argv) {
  if (argc != 2) {
    fprintf(stderr, "usage: %s <script>\n", argv[0]);
    return 2;
  }
  std::ifstream in(argv[1]);
  std::string line;
  uint32_t last = 0;
  while (std::getline(in, line)) {
    std::istringstream ss(line);
    std::string kind;
    ss >> kind;
    if (kind == "cmd") {
      Timed c;
      ss >> c.at;
      std::getline(ss >> std::ws, c.json);
      commands.push_back(c);
    } else if (kind == "press") {
      uint32_t at, ms;
      ss >> at >> ms;
      presses.push_back({at, at + ms});
    } else if (kind == "watch") {
      int pin;
      ss >> pin;
      watched.push_back(pin);
    } else if (kind == "drop_aux") {
      uint32_t at;
      ss >> at;
      drops.push_back(at);
    } else if (kind == "full_append") {
      uint32_t at;
      ss >> at;
      fullAppends.push_back(at);
    } else if (kind == "end") {
      ss >> last;
    }
  }

  setup();
  const uint32_t t0 = g_millis;
  std::vector<Run> runs;
  std::vector<uint32_t> highSince(watched.size(), 0);
  std::vector<bool> high(watched.size(), false);

  for (uint32_t t = 1; t <= last; t++) {
    g_millis = t0 + t;
    bool tookCommand = false;
    for (const Timed& c : commands) {
      if (c.at != t) continue;
      Serial.rx += c.json;
      Serial.rx += "\n";
      tookCommand = true;
    }
    for (uint32_t d : drops)
      if (d == t) dropAuxSteps();
    for (uint32_t f : fullAppends)
      if (f == t) fullAppend();
    for (const Press& p : presses) {
      if (t == p.from) g_inputPressed[PIN_LEVER_RH] = 1;
      if (t == p.to) g_inputPressed[PIN_LEVER_RH] = 0;
    }
    loop();
    if (tookCommand) reportChain(t);
    for (size_t i = 0; i < watched.size(); i++) {
      bool on = g_outLevel[watched[i]] == HIGH;
      if (on && !high[i]) highSince[i] = t;
      if (!on && high[i]) runs.push_back({watched[i], highSince[i], t});
      high[i] = on;
    }
  }
  for (size_t i = 0; i < watched.size(); i++)
    if (high[i]) runs.push_back({watched[i], highSince[i], last + 1});

  fputs(Serial.tx.c_str(), stdout);
  fputs(notes.c_str(), stdout);
  for (const Run& r : runs) printf("#high %d %lu %lu\n", r.pin, (unsigned long)r.from, (unsigned long)r.to);
  return 0;
}

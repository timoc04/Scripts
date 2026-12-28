#include <cassert>
#include <iostream>
#include <algorithm>
#include <limits>
#include "Arduino.h"
SerialStub Serial;
static uint32_t clockMs;
static int level;
uint32_t millis() { return clockMs; }
int digitalRead(int pin) { assert(pin == D1); return level; }
void pinMode(int pin, int mode) { assert(pin == D1 && mode == INPUT_PULLUP); }
void delay(unsigned long ms) { clockMs += ms; }
#include "../sacoa_serial_trigger_esp32_v3.cpp"

void reset(int input = HIGH, uint32_t t = 0) {
    level = input;
    clockMs = t;
    Serial.lines.clear(); Serial.space = 256;
    armed = false;
    triggerCount = rejectedCount = 0;
    setup();
}
void hold(int input, unsigned ms) {
    level = input;
    for (unsigned i = 0; i < ms; ++i) loop();
}
unsigned triggers() {
    return std::count(Serial.lines.begin(), Serial.lines.end(), "TRIGGER");
}

int main() {
    reset(); hold(HIGH, 40); hold(LOW, 40); hold(HIGH, 40);
    assert(triggers() == 1); std::cout << "PASS 40 ms pulse\n";
    reset(); hold(HIGH, 40); hold(LOW, 120); hold(HIGH, 40);
    assert(triggers() == 1); std::cout << "PASS 120 ms pulse\n";
    reset(); hold(HIGH, 40);
    for (int i = 0; i < 50; ++i) { hold(LOW, 5); hold(HIGH, 6); }
    assert(triggers() == 0 && rejectedCount == 50);
    hold(LOW, 40); assert(triggers() == 1);
    std::cout << "PASS short noise rejected; recovery\n";
    reset(); hold(HIGH, 40); hold(LOW, 100); hold(HIGH, 100);
    hold(LOW, 100); assert(triggers() == 2);
    std::cout << "PASS two pulses without 2 s cooldown\n";
    reset(); hold(HIGH, 40); hold(LOW, 100); hold(HIGH, 10000);
    hold(LOW, 100); assert(triggers() == 2);
    std::cout << "PASS repeated scan after 10 seconds\n";
    reset(); hold(HIGH, 40); hold(LOW, 16000);
    assert(triggers() == 1);
    hold(HIGH, 5); hold(LOW, 100); assert(triggers() == 1);
    hold(HIGH, 100); hold(LOW, 100); assert(triggers() == 2);
    std::cout << "PASS stuck-low and short release; recovery\n";
    reset(LOW); hold(LOW, 10000); assert(triggers() == 0);
    hold(HIGH, 40); hold(LOW, 40); assert(triggers() == 1);
    std::cout << "PASS startup LOW cannot unlock; recovery\n";
    reset(); hold(HIGH, 40);
    for (int i=0; i<1000; ++i) { hold(LOW, 40); hold(HIGH, 60); }
    assert(triggers() == 1000 && triggerCount == 1000 && rejectedCount == 0);
    assert(std::any_of(Serial.lines.begin(), Serial.lines.end(), [](const auto& s) {
        return s.find("STATUS v3") == 0;
    }));
    std::cout << "PASS 1000 pulses (100 ms period) and status\n";
    reset(HIGH, UINT32_MAX-35); hold(HIGH, 25); hold(LOW, 40);
    assert(triggers() == 1); std::cout << "PASS millis rollover\n";
    reset(); Serial.space = 0; hold(HIGH, 11000);
    assert(Serial.lines.empty());
    hold(LOW, 40); assert(triggers() == 1);
    std::cout << "PASS optional status skipped with full write buffer\n";
}

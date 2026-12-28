// Sacoa Display Lock v3 - Seeed Studio XIAO ESP32-C3 (D1).
// Output B must be an isolated, voltage-free contact between D1 and GND.
#include <Arduino.h>
#include <stdint.h>
#include <stdio.h>

const int PIN_PULSE = D1;
const uint32_t TRIGGER_HOLD_MS = 10;
const uint32_t RELEASE_HOLD_MS = 20;
const uint32_t STATUS_INTERVAL_MS = 10000;

bool armed = false;
int rawState = HIGH;
uint32_t changedAt = 0;
uint32_t lastStatusAt = 0;
uint32_t triggerCount = 0;
uint32_t rejectedCount = 0;

void setup() {
  pinMode(PIN_PULSE, INPUT_PULLUP);
  Serial.begin(9600);
  rawState = digitalRead(PIN_PULSE);
  changedAt = millis();
  lastStatusAt = changedAt;
  // Do not trigger on an input already LOW at boot. Wait for a clean release.
}

void loop() {
  const int state = digitalRead(PIN_PULSE);
  const uint32_t now = millis();

  if (state != rawState) {
    // A closure ended before it could be accepted. Count only while armed.
    if (armed && rawState == LOW && state == HIGH) {
      ++rejectedCount;
    }
    rawState = state;
    changedAt = now;
  }

  const uint32_t stableFor = now - changedAt; // wrap-safe
  if (!armed && rawState == HIGH && stableFor >= RELEASE_HOLD_MS) {
    armed = true;
  }
  if (armed && rawState == LOW && stableFor >= TRIGGER_HOLD_MS) {
    // Disarm before writing; one trigger per qualifying closure.
    armed = false;
    ++triggerCount;
    Serial.println("TRIGGER");
  }

  // Diagnostics, never interpreted as an unlock by the v3 PC script.
  // Don't wait for UART/USB buffer space for optional status messages.
  if (now - lastStatusAt >= STATUS_INTERVAL_MS) {
    lastStatusAt = now;
    char line[96];
    const int n = snprintf(line, sizeof(line),
      "STATUS v3 raw=%s armed=%u triggers=%lu rejected=%lu\r\n",
      rawState == HIGH ? "HIGH" : "LOW", armed ? 1u : 0u,
      (unsigned long)triggerCount, (unsigned long)rejectedCount);
    if (n > 0 && n < (int)sizeof(line) && Serial.availableForWrite() >= n) {
      Serial.write((const uint8_t*)line, (size_t)n);
    }
  }

  delay(1);
}

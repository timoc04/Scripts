// === Seeed Studio XIAO ESP32C3 – Sacoa Spark trigger v3 ===
// V1 met een korte LOW-filter tegen elektrische ruis.
#include <Arduino.h>

const int PIN_PULSE = D1;
const unsigned long DEBOUNCE_MS = 150;
const unsigned long MIN_PULSE_MS = 10;

uint32_t lastMs = 0;
uint32_t lowStartedAt = 0;
int lastState = HIGH;
bool pending = false;

void setup() {
  pinMode(PIN_PULSE, INPUT_PULLUP);
  Serial.begin(9600);
}

void loop() {
  int s = digitalRead(PIN_PULSE);
  uint32_t now = millis();

  // Net als v1: accepteer alleen een nieuwe dalende flank na de debounce.
  if (lastState == HIGH && s == LOW && (now - lastMs) > DEBOUNCE_MS) {
    lowStartedAt = now;
    pending = true;
  }

  // Negeer een puls die te kort is; wacht niet blokkerend.
  if (s == HIGH) {
    pending = false;
  } else if (pending && (now - lowStartedAt) >= MIN_PULSE_MS) {
    Serial.println("TRIGGER");
    lastMs = now;
    pending = false;
  }

  lastState = s;
}

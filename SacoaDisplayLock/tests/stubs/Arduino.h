#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string>
#include <vector>
#define HIGH 1
#define LOW 0
#define INPUT_PULLUP 2
#define D1 3
uint32_t millis();
int digitalRead(int pin);
void pinMode(int pin, int mode);
void delay(unsigned long ms);
struct SerialStub {
    std::vector<std::string> lines;
    int space = 256;
    void begin(unsigned long) {}
    void println(const char* line) { lines.emplace_back(line); }
    int availableForWrite() { return space; }
    size_t write(const uint8_t* data, size_t n) {
        lines.emplace_back(reinterpret_cast<const char*>(data), n);
        return n;
    }
};
extern SerialStub Serial;

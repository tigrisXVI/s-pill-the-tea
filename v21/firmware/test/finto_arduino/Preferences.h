#pragma once
#include "Arduino.h"
struct Preferences { bool begin(const char*, bool) { return true; } size_t putBytes(const char*, const void*, size_t n) { return n; }
  size_t getBytes(const char*, void*, size_t n) { return n; } size_t getBytesLength(const char*) { return 0; }
  float getFloat(const char*, float d) { return d; } long getLong(const char*, long d) { return d; } void putFloat(const char*, float) {} void putLong(const char*, long) {} };

#pragma once
#include "Arduino.h"
#define WL_CONNECTED 3
struct WiFiClass { int status() { return 0; } void begin(const char*, const char*) {} };
extern WiFiClass WiFi;
struct WiFiClient : Stream {};

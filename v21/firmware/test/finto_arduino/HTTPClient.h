#pragma once
#include "WiFiClientSecure.h"
struct HTTPClient { WiFiClient c; void useHTTP10(bool) {} void setTimeout(int) {} bool begin(WiFiClient&, const String&) { return true; }
  void addHeader(const char*, const String&) {} int sendRequest(const char*, const String&) { return 200; } Stream& getStream() { return c; } void end() {} };

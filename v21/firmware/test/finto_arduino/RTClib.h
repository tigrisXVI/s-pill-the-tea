#pragma once
#include <stdint.h>
struct DateTime { uint32_t u; DateTime(uint32_t x = 0) : u(x) {} uint32_t unixtime() const { return u; } };
struct RTC_DS3231 { bool begin() { return true; } bool lostPower() { return false; } DateTime now() { return DateTime(0); } void adjust(const DateTime&) {} };

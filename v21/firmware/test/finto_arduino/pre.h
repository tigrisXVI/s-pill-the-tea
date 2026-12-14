#define ARDUINOJSON_ENABLE_PROGMEM 0
#define ARDUINOJSON_ENABLE_ARDUINO_PRINT 0
#include "Arduino.h"
bool getLocalTime(struct tm*, int);
void configTzTime(const char*, const char*, const char*);

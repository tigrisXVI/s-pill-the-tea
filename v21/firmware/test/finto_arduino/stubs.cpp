#include "Arduino.h"
#include "WiFi.h"
#include "Wire.h"
#include "U8g2lib.h"
HardwareSerial Serial, Serial1; WiFiClass WiFi; TwoWire Wire;
const uint8_t u8g2_font_logisoso28_tn[1] = {0}, u8g2_font_7x14_tf[1] = {0};
#include <sys/time.h>
#include <time.h>
bool getLocalTime(struct tm*, int) { return false; }
void configTzTime(const char*, const char*, const char*) {}
extern void setup(); extern void loop();
int main() { setup(); for (int i = 0; i < 3; i++) loop(); puts("OK: setup() e loop() girano (hardware finto)"); return 0; }

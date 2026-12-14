#pragma once
#include "Arduino.h"
struct DFRobotDFPlayerMini { bool begin(Stream&, bool = true, bool = true) { return true; } void volume(int) {} void play(int) {} };

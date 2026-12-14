// finto Arduino per il controllo di compilazione sul computer
#pragma once
#define ARDUINO 10819
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <math.h>
#include <string>
#include <algorithm>
#include <stdarg.h>
#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define SERIAL_8N1 0
inline void pinMode(int, int) {}
inline void digitalWrite(int, int) {}
inline int digitalRead(int) { return 0; }
inline void delay(unsigned long) {}
inline void delayMicroseconds(unsigned) {}
inline unsigned long millis() { return 0; }
inline void yield() {}
inline void noInterrupts() {}
inline void interrupts() {}
inline void tone(int, unsigned, unsigned long = 0) {}
template <class T> T constrain(T x, T a, T b) { return x < a ? a : (x > b ? b : x); }
using std::min; using std::max;
class String {
 public:
  std::string s;
  String() {}
  String(const char* c) : s(c ? c : "") {}
  String(const std::string& x) : s(x) {}
  String(int v) : s(std::to_string(v)) {}
  String(long v) : s(std::to_string(v)) {}
  const char* c_str() const { return s.c_str(); }
  unsigned length() const { return s.size(); }
  String substring(unsigned a) const { return a < s.size() ? String(s.substr(a)) : String(""); }
  String substring(unsigned a, unsigned b) const { return a < s.size() ? String(s.substr(a, b - a)) : String(""); }
  long toInt() const { return atol(s.c_str()); }
  double toDouble() const { return atof(s.c_str()); }
  int lastIndexOf(char c) const { auto p = s.rfind(c); return p == std::string::npos ? -1 : (int)p; }
  bool concat(const char* c) { s += c; return true; }
  bool concat(const char* c, unsigned n) { s.append(c, n); return true; }
  bool concat(char c) { s += c; return true; }
  void reserve(unsigned n) { s.reserve(n); }
  String& operator+=(const String& o) { s += o.s; return *this; }
  String& operator+=(const char* o) { s += o; return *this; }
  bool operator==(const String& o) const { return s == o.s; }
  bool operator!=(const String& o) const { return s != o.s; }
  bool operator==(const char* o) const { return s == o; }
  bool operator!=(const char* o) const { return s != o; }
  char operator[](unsigned i) const { return s[i]; }
};
inline String operator+(const String& a, const String& b) { return String(a.s + b.s); }
inline String operator+(const String& a, const char* b) { return String(a.s + b); }
inline String operator+(const char* a, const String& b) { return String(std::string(a) + b.s); }
class Print { public: virtual size_t write(uint8_t) { return 1; } virtual size_t write(const uint8_t*, size_t n) { return n; } virtual ~Print() {} };
class Stream : public Print { public: virtual int read() { return -1; } virtual int available() { return 0; } virtual int peek() { return -1; }
  size_t readBytes(char*, size_t) { return 0; } void setTimeout(unsigned long) {} };
class HardwareSerial : public Stream { public:
  void begin(long, int = 0, int = -1, int = -1) {}
  void printf(const char* f, ...) { va_list a; va_start(a, f); vprintf(f, a); va_end(a); }
  void println(const char* s) { puts(s); } void println(const String& s) { puts(s.c_str()); }
  float parseFloat() { return 0; } long parseInt() { return 0; } int available() override { return 0; } int read() override { return -1; } };
extern HardwareSerial Serial, Serial1;
class Printable { public: virtual size_t printTo(Print&) const = 0; virtual ~Printable() {} };

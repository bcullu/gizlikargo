// Sahte LittleFS: dosyalari bilgisayardaki build/fs klasorunde tutar.
#pragma once
#include <sys/stat.h>

#include "Arduino.h"

#define FILE_READ "r"
#define FILE_WRITE "w"
#define FILE_APPEND "a"

class File {
  FILE* f = nullptr;

 public:
  File() {}
  explicit File(FILE* fp) : f(fp) {}
  operator bool() const { return f != nullptr; }
  size_t size() {
    long cur = ftell(f);
    fseek(f, 0, SEEK_END);
    long s = ftell(f);
    fseek(f, cur, SEEK_SET);
    return (size_t)s;
  }
  size_t position() { return (size_t)ftell(f); }
  bool seek(uint32_t pos) { return fseek(f, (long)pos, SEEK_SET) == 0; }
  int available() { return (int)(size() - position()); }
  String readStringUntil(char term) {
    String s;
    int c;
    while ((c = fgetc(f)) != EOF && c != term) s.push_back((char)c);
    return s;
  }
  size_t print(unsigned long v) { return (size_t)fprintf(f, "%lu", v); }
  size_t printf(const char* fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    int n = vfprintf(f, fmt, ap);
    va_end(ap);
    return (size_t)n;
  }
  void close() {
    if (f) fclose(f);
    f = nullptr;
  }
};

class LittleFSClass {
 public:
  std::string root = "build/fs";
  bool begin(bool = false) {
    mkdir(root.c_str(), 0755);
    return true;
  }
  bool exists(const char* path) {
    struct stat st;
    return stat((root + path).c_str(), &st) == 0;
  }
  File open(const char* path, const char* mode) { return File(fopen((root + path).c_str(), mode)); }
};
extern LittleFSClass LittleFS;

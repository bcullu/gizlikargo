// Sahte HTTPClient: istegi sistemdeki curl ile gercek test sunucusuna gonderir.
#pragma once
#include "WiFi.h"

class HTTPClient {
  std::string url;
  std::string headers;

 public:
  void setTimeout(int) {}
  bool begin(WiFiClient&, String u) {
    url = u;
    headers.clear();
    return true;
  }
  void addHeader(const char* name, const char* value) {
    headers += std::string(" -H '") + name + ": " + value + "'";
  }
  int POST(String body) {
    FILE* f = fopen("build/post_body.json", "w");
    fputs(body.c_str(), f);
    fclose(f);
    std::string cmd = "curl -s --noproxy '*' -m 5 -o /dev/null -w '%{http_code}'" + headers +
                      " --data-binary @build/post_body.json '" + url + "'";
    FILE* p = popen(cmd.c_str(), "r");
    char buf[16] = {0};
    if (!fgets(buf, sizeof(buf), p)) buf[0] = 0;
    pclose(p);
    int code = atoi(buf);
    return code > 0 ? code : -1;
  }
  void end() {}
};

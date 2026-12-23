// A local smoke test for Chromium Net and the embedded ICU data.
#include <iostream>

#include "base/at_exit.h"
#include "base/i18n/icu_util.h"
#include "net/http/http_request_headers.h"
#include "url/gurl.h"

int main() {
  base::AtExitManager exit_manager;
  if (!base::i18n::InitializeICU())
    return 1;
  GURL url("https://b%C3%BCcher.test/");
  net::HttpRequestHeaders headers;
  headers.SetHeader("Host", url.host());
  if (headers.GetHeader("Host").value_or("") != "xn--bcher-kva.test")
    return 1;
  std::cout << url.spec() << '\n';
  return 0;
}

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/*
BUG: Use-after-free. Returning a pointer to freed heap memory.
*/

static char *build_message(const char *name) {
  char *msg = (char *)malloc(32);
  if (!msg) return NULL;
  snprintf(msg, 32, "hi %s", name);
  free(msg);
  // BUG: msg is freed; returning it is UAF
  return msg;
}

int main(void) {
  char *m = build_message("bob");
  if (m) {
    puts(m);
  }
  free(m);
  return 0;
}

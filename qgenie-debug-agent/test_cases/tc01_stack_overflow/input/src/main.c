#include <stdio.h>
#include <string.h>

/*
BUG: Classic stack buffer overflow via strcpy into a fixed-size buffer.
*/

static void greet(const char *name) {
  char buf[8];
  // BUG: name may exceed 7 chars + NUL
  strcpy(buf, name);
  printf("Hello %s\n", buf);
}

int main(int argc, char **argv) {
  const char *name = (argc > 1) ? argv[1] : "AAAAAAAAAAAAAA";
  greet(name);
  return 0;
}

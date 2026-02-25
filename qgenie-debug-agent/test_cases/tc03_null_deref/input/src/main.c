#include <stdio.h>
#include <stdlib.h>

/*
BUG: NULL pointer dereference due to unchecked allocation failure and unchecked argv.
*/

int main(int argc, char **argv) {
  int n = (argc > 1) ? atoi(argv[1]) : 1000000000; // huge value to encourage malloc failure
  int *arr = (int *)malloc((size_t)n * sizeof(int));

  // BUG: arr may be NULL
  arr[0] = 42;

  printf("%d\n", arr[0]);
  free(arr);
  return 0;
}

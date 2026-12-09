/* RF7: same C engine as ESP-IDF; binary stdin real windows, binary stdout. */
#include "b2_engine.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(int argc, char **argv) {
  if (argc != 3)
    return 2;
  FILE *f = fopen(argv[1], "rb");
  if (!f)
    return 3;
  fseek(f, 0, SEEK_END);
  long n = ftell(f);
  rewind(f);
  void *p = malloc((size_t)n);
  if (!p || fread(p, 1, (size_t)n, f) != (size_t)n)
    return 4;
  fclose(f);
  b2_model m;
  if (b2_load(&m, p, (size_t)n)) {
    free(p);
    return 5;
  }
  float v[1200], out[3072];
  while (fread(v, 4, 1200, stdin) == 1200) {
    int size = 0;
    if (!strcmp(argv[2], "features")) {
      b2_features(v, out);
      size = 35;
    } else if (!strcmp(argv[2], "gaf")) {
      b2_gaf(&m, v, out);
      size = 3072;
    } else {
      int cls = b2_predict(&m, v, out + 1);
      if (cls < 0)
        return 6;
      out[0] = (float)cls;
      size = 6;
    }
    if (fwrite(out, 4, (size_t)size, stdout) != (size_t)size)
      return 7;
  }
  free(p);
  return ferror(stdin) ? 8 : 0;
}

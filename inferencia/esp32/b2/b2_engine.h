#ifndef B2_ENGINE_H
#define B2_ENGINE_H
#include <stddef.h>
#include <stdint.h>
#define B2_ARENA_FLOATS (3072 + 16384 + 4096)
typedef struct {
  const float *f[64];
  const int32_t *i[64];
  uint32_t n[64], id, bytes;
} b2_model;
/* One caller at a time. Host and MCU use the same engine and fixed arena. */
int b2_load(b2_model *m, const void *data, size_t bytes);
void b2_features(const float *v, float *out);
void b2_gaf(const b2_model *m, const float *v, float *out);
int b2_predict(const b2_model *m, const float *v, float out[5]);
/* Orientation-independent rest detector shared by host and ESP32. */
int b2_is_quiet(const float *v);
size_t b2_arena_bytes(void);
void b2_yield(void); /* Platform hook: periodically let idle/watchdog run. */
#endif

#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#ifdef TIC3_B2
void b2_init(void);
bool b2_local(void);
void b2_reset(void);
void b2_sample(const int16_t xyz[3]);
size_t b2_status(char *out, size_t capacity);
void b2_command(const char *json, size_t bytes);

#else
static inline void b2_init(void) {}
static inline bool b2_local(void) { return false; }
static inline void b2_reset(void) {}
static inline void b2_sample(const int16_t xyz[3]) { (void)xyz; }
static inline size_t b2_status(char *out, size_t n) { (void)out;(void)n;return 0; }
static inline void b2_command(const char *json, size_t n) { (void)json;(void)n; }
#endif

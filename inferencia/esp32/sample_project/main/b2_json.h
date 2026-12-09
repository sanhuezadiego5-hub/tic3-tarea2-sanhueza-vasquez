#pragma once
/* Deliberately limited flat JSON for protocol commands. No dynamic allocation,
 * escapes, nested values or fractional numbers accepted. */
#include <ctype.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
typedef struct {
  char *name, *valuestring;
  uint32_t number;
  bool string;
} b2_field;
typedef struct {
  char text[1105];
  b2_field fields[10];
  unsigned count;
} b2_json;
static inline void b2_space(char **p) {
  while (isspace((unsigned char)**p))
    (*p)++;
}
static inline char *b2_string(char **p) {
  if (*(*p)++ != '"')
    return NULL;
  char *v = *p;
  while (**p && **p != '"') {
    if ((unsigned char)**p < 32 || **p == '\\')
      return NULL;
    (*p)++;
  }
  if (**p != '"')
    return NULL;
  *(*p)++ = 0;
  return v;
}
static inline bool b2_parse(b2_json *j, const char *text, size_t n) {
  if (n >= sizeof(j->text))
    return false;
  memcpy(j->text, text, n);
  j->text[n] = 0;
  j->count = 0;
  char *p = j->text;
  b2_space(&p);
  if (*p++ != '{')
    return false;
  b2_space(&p);
  if (*p == '}') {
    p++;
    b2_space(&p);
    return !*p;
  }
  for (;;) {
    if (j->count >= 10)
      return false;
    b2_field *f = &j->fields[j->count++];
    f->name = b2_string(&p);
    if (!f->name)
      return false;
    for (unsigned k = 0; k + 1 < j->count; k++)
      if (!strcmp(j->fields[k].name, f->name))
        return false;
    b2_space(&p);
    if (*p++ != ':')
      return false;
    b2_space(&p);
    f->string = *p == '"';
    if (f->string) {
      f->valuestring = b2_string(&p);
      if (!f->valuestring)
        return false;
    } else {
      if (!isdigit((unsigned char)*p))
        return false;
      char *end;
      unsigned long long x = strtoull(p, &end, 10);
      if (x > UINT32_MAX || end == p)
        return false;
      f->number = (uint32_t)x;
      p = end;
    }
    b2_space(&p);
    if (*p == '}') {
      p++;
      b2_space(&p);
      return !*p;
    }
    if (*p++ != ',')
      return false;
    b2_space(&p);
  }
}
static inline b2_field *b2_get(b2_json *j, const char *name) {
  for (unsigned k = 0; k < j->count; k++)
    if (!strcmp(j->fields[k].name, name))
      return &j->fields[k];
  return NULL;
}

#include "b2_runtime.h"
#include "b2_engine.h"
#include "b2_json.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_partition.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "imu_transport.h"
#include "psa/crypto.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#define PART_BYTES (384 * 1024)
#define VALID_OFFSET (PART_BYTES - 64)
#define VALID_MAGIC 0x32424d56u
static portMUX_TYPE lock = portMUX_INITIALIZER_UNLOCKED;
static const esp_partition_t *part;
static esp_partition_mmap_handle_t mapping;
static const void *mapped;
static b2_model model;
static float ring[1200], window[1200];
static uint32_t count, generation, pending_gen, result_no, ack, model_id,
    omitted, scheduled_count;
static uint32_t preview_cursor;
static bool local_mode, busy, pending, test_pending, valid, result_quiet;
static TaskHandle_t worker;
static uint32_t transfer_size, received;
static uint8_t expected_sha[32];
static char error[96];
static int result_class;
static float result_out[5], elapsed;
static uint32_t result_generation;
static bool result_test;
static size_t test_received;
static void fail(const char *s) { snprintf(error, sizeof(error), "%s", s); }
void b2_yield(void) { vTaskDelay(1); }
bool b2_local(void) {
  portENTER_CRITICAL(&lock);
  bool v = local_mode;
  portEXIT_CRITICAL(&lock);
  return v;
}
void b2_reset(void) {
  portENTER_CRITICAL(&lock);
  count = 0;
  scheduled_count = 0;
  preview_cursor = 0;
  generation++;
  pending = false;
  valid = false;
  result_test = false;
  portEXIT_CRITICAL(&lock);
}
/* Queue the newest complete window every 200 new samples. If inference was
 * still running at a stride boundary, completion queues the latest one now. */
static bool schedule_latest_locked(void) {
  if (count < 400 || busy || pending || count - scheduled_count < 200)
    return false;
  uint32_t start = count % 400;
  for (int t = 0; t < 400; t++)
    memcpy(window + t * 3, ring + ((start + t) % 400) * 3, 12);
  pending = true;
  test_pending = false;
  pending_gen = generation;
  scheduled_count = count;
  return true;
}
void b2_sample(const int16_t xyz[3]) {
  bool notify;
  portENTER_CRITICAL(&lock);
  uint32_t p = count % 400;
  for (int e = 0; e < 3; e++)
    ring[p * 3 + e] = (float)xyz[e] * (8.0f / 32768.0f);
  count++;
  if (count >= 400 && (count - 400) % 200 == 0 && (busy || pending))
    omitted++;
  notify = schedule_latest_locked();
  portEXIT_CRITICAL(&lock);
  if (notify)
    xTaskNotifyGive(worker);
}
static void inference_task(void *unused) {
  (void)unused;
  for (;;) {
    ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
    portENTER_CRITICAL(&lock);
    bool run = pending && model_id && !busy;
    uint32_t gen = pending_gen;
    bool test = test_pending;
    if (run) {
      busy = true;
      pending = false;
    }
    portEXIT_CRITICAL(&lock);
    if (!run)
      continue;
    float out[5];
    int64_t start = esp_timer_get_time();
    int c = b2_predict(&model, window, out);
    float ms = (float)(esp_timer_get_time() - start) / 1000.0f;
    bool quiet = c == 4 && b2_is_quiet(window);
    portENTER_CRITICAL(&lock);
    busy = false;
    if (gen == generation && c >= 0) {
      result_class = c;
      memcpy(result_out, out, 20);
      elapsed = ms;
      valid = true;
      result_no++;
      result_generation = gen;
      result_test = test;
      result_quiet = quiet;
    }
    bool notify = schedule_latest_locked();
    portEXIT_CRITICAL(&lock);
    if (notify)
      xTaskNotifyGive(worker);
  }
}
static int unhex(const char *s, uint8_t *out, size_t limit) {
  size_t n = strlen(s);
  if (n % 2 || n / 2 > limit)
    return -1;
  for (size_t i = 0; i < n; i += 2) {
    unsigned a, b;
    char c = s[i], d = s[i + 1];
    a = c >= '0' && c <= '9'   ? (unsigned)(c - '0')
        : c >= 'a' && c <= 'f' ? (unsigned)(c - 'a' + 10)
                               : 99;
    b = d >= '0' && d <= '9'   ? (unsigned)(d - '0')
        : d >= 'a' && d <= 'f' ? (unsigned)(d - 'a' + 10)
                               : 99;
    if (a > 15 || b > 15)
      return -1;
    out[i / 2] = (uint8_t)(a * 16 + b);
  }
  return (int)n / 2;
}
static bool verify_and_map(uint32_t bytes, const uint8_t sha[32]) {
  uint8_t buf[512], digest[32];
  psa_hash_operation_t ctx = PSA_HASH_OPERATION_INIT;
  if (psa_hash_setup(&ctx, PSA_ALG_SHA_256) != PSA_SUCCESS)
    return false;
  for (uint32_t off = 0; off < bytes;) {
    size_t n = bytes - off;
    if (n > sizeof(buf))
      n = sizeof(buf);
    if (esp_partition_read(part, off, buf, n) != ESP_OK) {
      psa_hash_abort(&ctx);
      return false;
    }
    if (psa_hash_update(&ctx, buf, n) != PSA_SUCCESS) {
      psa_hash_abort(&ctx);
      return false;
    }
    off += n;
    b2_yield();
  }
  size_t hash_size;
  if (psa_hash_finish(&ctx, digest, sizeof(digest), &hash_size) != PSA_SUCCESS)
    return false;
  psa_hash_abort(&ctx);
  if (memcmp(sha, digest, 32))
    return false;
  if (esp_partition_mmap(part, 0, bytes, ESP_PARTITION_MMAP_DATA, &mapped,
                         &mapping) != ESP_OK)
    return false;
  if (b2_load(&model, mapped, bytes)) {
    esp_partition_munmap(mapping);
    mapped = NULL;
    return false;
  }
  return true;
}
void b2_init(void) {
  part = esp_partition_find_first(ESP_PARTITION_TYPE_DATA,
                                  ESP_PARTITION_SUBTYPE_ANY, "model");
  configASSERT(part && part->size == PART_BYTES);
  uint32_t footer[16];
  if (esp_partition_read(part, VALID_OFFSET, footer, sizeof(footer)) ==
          ESP_OK &&
      footer[0] == VALID_MAGIC && footer[1] >= 1024 &&
      footer[1] <= VALID_OFFSET &&
      verify_and_map(footer[1], (const uint8_t *)(footer + 2)))
    model_id = model.id;
  configASSERT(xTaskCreatePinnedToCore(inference_task, "b2_infer", 8192, NULL,
                                       3, &worker, 1) == pdPASS);
  ESP_LOGI("b2", "Arena estatica: %u bytes; modelo %lu; core inferencia 1",
           (unsigned)b2_arena_bytes(), (unsigned long)model_id);
}
size_t b2_status(char *out, size_t capacity) {
  int c;
  float prob, ms, copied_scores[5];
  bool v, is_test, b, loc, quiet;
  uint32_t id, seq, gen, acknowledged, n, rcv, total, dropped;
  uint32_t preview_first, preview_generation;
  size_t preview_count = 0;
  int16_t preview_raw[20 * 3];
  portENTER_CRITICAL(&lock);
  c = result_class;
  v = valid;
  memcpy(copied_scores, result_out, sizeof(copied_scores));
  prob = copied_scores[c];
  ms = elapsed;
  is_test = result_test;
  quiet = result_quiet;
  b = busy;
  loc = local_mode;
  id = model_id;
  seq = result_no;
  gen = result_generation;
  acknowledged = ack;
  n = count;
  rcv = received;
  total = transfer_size;
  dropped = omitted;
  /* A bounded snapshot of new raw XYZ samples for the live graph. At 200 Hz,
   * 20 records cover 100 ms. Sequence gaps let the receiver clear old traces
   * after slow exchanges/reconnections instead of inventing missing samples. */
  preview_first = preview_cursor;
  preview_generation = generation;
  if (loc && n >= preview_cursor) {
    if (n - preview_first > 20)
      preview_first = n - 20;
    preview_count = n - preview_first;
    for (size_t i = 0; i < preview_count; i++)
      for (int axis = 0; axis < 3; axis++)
        preview_raw[i * 3 + axis] =
            (int16_t)(ring[((preview_first + i) % 400) * 3 + axis] * 4096.0f);
  }
  preview_cursor = n;
  portEXIT_CRITICAL(&lock);
  size_t free = heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
         minimum = heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL |
                                                   MALLOC_CAP_8BIT),
         largest = heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL |
                                                    MALLOC_CAP_8BIT);
  /* Big-endian int16 encoded as hex, independent of MCU byte order.
   * Conversion back to raw is exact: sensor g scale is the power of two 1/4096.
   */
  static const char digits[] = "0123456789abcdef";
  char preview_hex[20 * 12 + 1];
  for (size_t i = 0; i < preview_count * 3; i++) {
    uint16_t value = (uint16_t)preview_raw[i];
    for (int j = 0; j < 4; j++)
      preview_hex[i * 4 + j] = digits[(value >> (12 - j * 4)) & 15];
  }
  preview_hex[preview_count * 12] = 0;
  char scores[176] = "";
  if (is_test)
    snprintf(scores, sizeof(scores), ",\"out\":[%.9g,%.9g,%.9g,%.9g,%.9g]",
             (double)copied_scores[0], (double)copied_scores[1],
             (double)copied_scores[2], (double)copied_scores[3],
             (double)copied_scores[4]);
  int length = snprintf(
      out, capacity,
      "{\"v\":1,\"destination\":\"%s\",\"id\":%lu,\"ack\":%lu,\"error\":\"%s\","
      "\"busy\":%s,\"received\":%lu,\"total\":%lu,\"valid\":%s,\"seq\":%lu,"
      "\"generation\":%lu,\"samples\":%lu,\"class\":%d,\"quiet_gate\":%s,\"value\":%.9g%s,\"ms\":"
      "%.4f,\"test\":%s,\"free\":%u,\"minimum\":%u,\"largest\":%u,\"arena\":%u,"
      "\"engine_static\":%u,\"model_bytes\":%lu,\"partition\":%u,\"cpu_mhz\":"
      "240,\"missed_windows\":%lu,\"preview_first\":%lu,\"preview_gen\":%lu,"
      "\"preview\":\"%s\"}",
      loc ? "esp32" : "raspberry", (unsigned long)id,
      (unsigned long)acknowledged, error, b ? "true" : "false",
      (unsigned long)rcv, (unsigned long)total, v ? "true" : "false",
      (unsigned long)seq, (unsigned long)gen, (unsigned long)n, c,
      quiet ? "true" : "false", (double)prob,
      scores, (double)ms, is_test ? "true" : "false", (unsigned)free,
      (unsigned)minimum, (unsigned)largest, (unsigned)b2_arena_bytes(),
      (unsigned)(b2_arena_bytes() + sizeof(ring) + sizeof(window) +
                 sizeof(model)),
      (unsigned long)(id ? model.bytes : 0), PART_BYTES, (unsigned long)dropped,
      (unsigned long)preview_first, (unsigned long)preview_generation,
      preview_hex);
  return length > 0 && (size_t)length < capacity ? (size_t)length : 0;
}
void b2_command(const char *json, size_t bytes) {
  b2_json object, *j = &object;
  if (!b2_parse(j, json, bytes)) {
    fail("JSON invalido");
    return;
  }
  b2_field *s = b2_get(j, "seq"), *o = b2_get(j, "op");
  if (!(s && !s->string) || !(o && o->string)) {
    return;
  }
  uint32_t seq = (uint32_t)s->number;
  if (seq == ack) {
    return;
  }
  error[0] = 0;
  const char *op = o->valuestring;
  portENTER_CRITICAL(&lock);
  bool occupied = busy || pending;
  if (!occupied)
    busy = true;
  portEXIT_CRITICAL(&lock);
  if (occupied) {
    fail("Inferencia ocupada; detener y esperar");
    ack = seq;
    return;
  }
  if (imu_transport_capture_requested()) {
    fail("Detener adquisicion antes del comando B2");
    goto done;
  }
  if (!strcmp(op, "mode")) {
    b2_field *v = b2_get(j, "destination");
    if (!(v && v->string) || (strcmp(v->valuestring, "esp32") &&
                              strcmp(v->valuestring, "raspberry"))) {
      fail("Destino invalido");
      goto done;
    }
    b2_reset();
    portENTER_CRITICAL(&lock);
    local_mode = !strcmp(v->valuestring, "esp32");
    portEXIT_CRITICAL(&lock);
  } else if (!strcmp(op, "begin")) {
    b2_field *n = b2_get(j, "size"), *h = b2_get(j, "sha256");
    if (!(n && !n->string) || n->number < 1024 || n->number > VALID_OFFSET ||
        !(h && h->string) || unhex(h->valuestring, expected_sha, 32) != 32) {
      fail("BEGIN invalido");
      goto done;
    }
    b2_reset();
    model_id = 0;
    if (mapped) {
      esp_partition_munmap(mapping);
      mapped = NULL;
    }
    memset(&model, 0, sizeof(model));
    transfer_size = (uint32_t)n->number;
    received = 0;
    if (esp_partition_erase_range(part, 0, part->size) != ESP_OK)
      fail("Error borrado flash");
  } else if (!strcmp(op, "chunk") || !strcmp(op, "test_chunk")) {
    bool test = !strcmp(op, "test_chunk");
    b2_field *v = b2_get(j, "hex"), *off = b2_get(j, "offset");
    uint8_t buf[384];
    int n = (v && v->string) ? unhex(v->valuestring, buf, sizeof(buf)) : -1;
    size_t at = test ? test_received : received,
           limit = test ? sizeof(window) : transfer_size;
    if (n <= 0 || !(off && !off->string) || off->number != at ||
        at + (size_t)n > limit) {
      fail("CHUNK offset/tamano invalido");
      goto done;
    }
    if (test) {
      memcpy((uint8_t *)window + at, buf, (size_t)n);
      test_received += (size_t)n;
    } else if (esp_partition_write(part, at, buf, (size_t)n) != ESP_OK)
      fail("Error escritura flash");
    else
      received += (uint32_t)n;
  } else if (!strcmp(op, "commit")) {
    if (!transfer_size || received != transfer_size ||
        !verify_and_map(transfer_size, expected_sha)) {
      fail("COMMIT: SHA256/estructura invalida");
      goto done;
    }
    uint32_t footer[16] = {VALID_MAGIC, transfer_size};
    memcpy(footer + 2, expected_sha, 32);
    if (esp_partition_write(part, VALID_OFFSET, footer, sizeof(footer)) !=
        ESP_OK) {
      esp_partition_munmap(mapping);
      mapped = NULL;
      fail("Error commit flash");
      goto done;
    }
    model_id = model.id;
    b2_reset();
  } else if (!strcmp(op, "test_begin")) {
    if (!model_id) {
      fail("Sin modelo");
      goto done;
    }
    b2_reset();
    test_received = 0;
  } else if (!strcmp(op, "test_run")) {
    if (test_received != sizeof(window) || !model_id) {
      fail("Ventana test incompleta");
      goto done;
    }
    for (int k = 0; k < 1200; k++)
      if (!isfinite(window[k])) {
        fail("Test no finito");
        goto done;
      }
    portENTER_CRITICAL(&lock);
    pending_gen = generation;
    pending = true;
    test_pending = true;
    portEXIT_CRITICAL(&lock);
  } else
    fail("Operacion B2 desconocida");
done:
  portENTER_CRITICAL(&lock);
  ack = seq;
  busy = false;
  bool notify = pending;
  portEXIT_CRITICAL(&lock);
  if (notify)
    xTaskNotifyGive(worker);
}

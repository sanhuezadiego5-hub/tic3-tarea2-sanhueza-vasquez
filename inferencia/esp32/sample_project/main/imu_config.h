#pragma once
#include <stdbool.h>
#include <stdint.h>
#define IMU_CONFIG_BYTES 32u
#define IMU_CAPTURE_HZ 200u
#ifdef TIC3_B1_STREAM
/* Transporte para inferencia en Raspberry; sin modelos dentro de ESP32. */
#define IMU_CAPTURE_INTERVAL_MS 1000u
#define IMU_CAPTURE_WINDOW_SAMPLES 200u
#define IMU_CAPTURE_TOTAL_SAMPLES 0u
#define IMU_CAPTURE_CONTRACT 3u
#else
#define IMU_CAPTURE_INTERVAL_MS 2000u
#define IMU_CAPTURE_WINDOW_SAMPLES 400u
#define IMU_CAPTURE_TOTAL_SAMPLES 4000u
#define IMU_CAPTURE_CONTRACT 2u
#endif
typedef struct {
    uint16_t accel_hz, accel_range;
    uint32_t interval_ms, accel_samples;
    uint8_t parallel, udp, json, blocks;
} imu_config_t;
void imu_config_defaults(imu_config_t *config);
bool imu_config_valid(const imu_config_t *config);
void imu_config_pack(const imu_config_t *config, uint8_t out[IMU_CONFIG_BYTES]);
bool imu_config_unpack(const uint8_t *bytes, uint32_t length, imu_config_t *config);

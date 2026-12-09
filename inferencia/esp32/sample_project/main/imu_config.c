#include "imu_config.h"
#include <string.h>
static void p16(uint8_t *p,uint16_t v){p[0]=v>>8;p[1]=v;}
static void p32(uint8_t *p,uint32_t v){for(int i=0;i<4;i++)p[i]=v>>(24-8*i);}
void imu_config_defaults(imu_config_t *c){
    *c=(imu_config_t){.accel_hz=IMU_CAPTURE_HZ,.accel_range=8,
        .interval_ms=IMU_CAPTURE_INTERVAL_MS,.accel_samples=IMU_CAPTURE_TOTAL_SAMPLES,
        .parallel=1,.blocks=2};
}
bool imu_config_valid(const imu_config_t *c){
    imu_config_t expected;imu_config_defaults(&expected);
    return c && c->accel_hz==expected.accel_hz && c->accel_range==8 &&
        c->interval_ms==expected.interval_ms && c->accel_samples==expected.accel_samples &&
        c->parallel==1 && c->udp==0 && c->json==0 && c->blocks==2;
}
void imu_config_pack(const imu_config_t *c,uint8_t out[IMU_CONFIG_BYTES]){
    memset(out,0,IMU_CONFIG_BYTES);p16(out,c->accel_hz);p16(out+4,c->accel_range);
    p32(out+8,c->interval_ms);p32(out+12,c->accel_samples);
    out[20]=c->parallel;out[21]=c->udp;out[22]=c->json;out[23]=c->blocks;
    out[24]=IMU_CAPTURE_CONTRACT;
}
bool imu_config_unpack(const uint8_t *p,uint32_t length,imu_config_t *c){
    if(!p||!c||length!=IMU_CONFIG_BYTES)return false;
    imu_config_t expected;uint8_t bytes[IMU_CONFIG_BYTES];imu_config_defaults(&expected);
    imu_config_pack(&expected,bytes);
    if(memcmp(p,bytes,IMU_CONFIG_BYTES))return false;
    *c=expected;return true;
}

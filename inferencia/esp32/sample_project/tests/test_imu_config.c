#include "imu_config.h"
#include "imu_wire.h"
#include <assert.h>
#include <stdio.h>
int main(int argc,char **argv){
    imu_config_t c,d;uint8_t payload[32],packet[128];imu_config_defaults(&c);
    assert(c.accel_hz==200 && c.interval_ms==IMU_CAPTURE_INTERVAL_MS && c.accel_range==8 && c.accel_samples==IMU_CAPTURE_TOTAL_SAMPLES);
    assert(imu_config_valid(&c));imu_config_pack(&c,payload);
    assert(payload[24]==IMU_CAPTURE_CONTRACT && payload[2]==0 && payload[3]==0 && payload[16]==0);
    assert(imu_config_unpack(payload,32,&d));
    c.accel_hz=100;assert(!imu_config_valid(&c));imu_config_defaults(&c);
    c.interval_ms=IMU_CAPTURE_INTERVAL_MS==1000?2000:1000;assert(!imu_config_valid(&c));imu_config_defaults(&c);
    c.accel_samples=3999;assert(!imu_config_valid(&c));imu_config_defaults(&c);
    c.udp=1;assert(!imu_config_valid(&c));
    payload[24]=0;assert(!imu_config_unpack(payload,32,&d));payload[24]=IMU_CAPTURE_CONTRACT;
    payload[3]=200;assert(!imu_config_unpack(payload,32,&d));payload[3]=0;
    size_t n=imu_wire_encode_extended(9,10,20,3,255,payload,32,packet,sizeof(packet));assert(n==128);
    if(argc==2){FILE *f=fopen(argv[1],"wb");assert(f);assert(fwrite(packet,1,n,f)==n);fclose(f);}
    return 0;
}

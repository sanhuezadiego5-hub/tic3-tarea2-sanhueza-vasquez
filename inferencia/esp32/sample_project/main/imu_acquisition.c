/* Accelerometer-only producer on core 1, TCP consumer on core 0.
 * A window closes on sample 400, never on the host's FIFO polling timer. */
#include <stdio.h>
#include <stdint.h>
#include <inttypes.h>
#include <stdlib.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "esp_timer.h"
#include "esp_heap_caps.h"
#include "esp_mac.h"
#include "esp_random.h"
#include "esp_log.h"
#include "bmi270_sensor.h"
#include "imu_acquisition.h"
#include "imu_stream.h"
#include "imu_wire.h"
#include "imu_output.h"
#include "imu_transport.h"
#include "imu_wifi.h"
#include "b2_runtime.h"

#define BLOCKS 2
#define SAMPLE_US 5000u
#define WINDOW_US ((int64_t)IMU_CAPTURE_INTERVAL_MS * 1000)
static const char *TAG="imu_acquisition";
static imu_config_t s_runtime;
static imu_block_t s_blocks[BLOCKS];
static void *s_storage[BLOCKS];
static imu_block_t *s_active;
static QueueHandle_t s_free,s_ready;
static uint64_t s_device_id,s_boot_id;
static uint32_t s_sample_seq,s_collected,s_window_seq;
static int64_t s_window_start;
static bool s_fault;

static void start_block(imu_block_t *b){
    imu_block_init(b,IMU_ACCEL,IMU_CAPTURE_HZ,8,s_window_seq,s_window_start,0,IMU_CAPTURE_INTERVAL_MS);
    b->flags=IMU_WIRE_FLAG_NOMINAL_TIME;
}
static esp_err_t write_reg(uint8_t reg,uint8_t value){return bmi270_sensor_write_register(reg,value);}
static esp_err_t fifo_start(void){
    esp_err_t err;
    if((err=write_reg(0x49,0))!=ESP_OK || (err=write_reg(0x45,0x88))!=ESP_OK ||
       (err=write_reg(0x48,0x01))!=ESP_OK || (err=write_reg(0x7e,0xb0))!=ESP_OK ||
       (err=write_reg(0x49,0x50))!=ESP_OK)return err; /* Header + acceleration only. */
    return ESP_OK;
}
static void on_fifo_sample(void *context,imu_stream_id_t stream,const int16_t xyz[3]){
    uint64_t read_us=*(const uint64_t *)context;
    if(stream!=IMU_ACCEL || s_fault)return;
    if(b2_local()){b2_sample(xyz);s_sample_seq++;s_collected++;return;}
#if IMU_CAPTURE_TOTAL_SAMPLES > 0
    if(s_collected>=IMU_CAPTURE_TOTAL_SAMPLES)return;
#endif
    if(!s_active){
#ifdef TIC3_B1_STREAM
        /* A slow TCP consumer can temporarily occupy both output buffers.
         * Keep draining the sensor FIFO and skip this logical window instead
         * of latching a sensor fault. Resume only at the next 200-sample
         * boundary so every transmitted B1 block remains complete and valid. */
        if((s_sample_seq % IMU_CAPTURE_WINDOW_SAMPLES)!=0){s_sample_seq++;s_collected++;return;}
        if(xQueueReceive(s_free,&s_active,0)!=pdTRUE){
            s_window_seq++;s_window_start+=WINDOW_US;s_sample_seq++;s_collected++;
            if((s_window_seq&7u)==0u)ESP_LOGW(TAG,"TCP sin buffer libre; se omiten ventanas hasta liberar salida (seq=%"PRIu32")",s_window_seq);
            return;
        }
#else
        if(xQueueReceive(s_free,&s_active,0)!=pdTRUE){s_fault=true;return;}
#endif
        start_block(s_active);
    }
    /* Times in DATA are nominal sample times, explicitly flagged on the wire.
     * FIFO host-read time is used only by the live preview, never as sample time. */
    uint64_t nominal=(uint64_t)s_active->window_start_us+s_active->count*SAMPLE_US;
    if(!imu_block_append(s_active,xyz,nominal,s_sample_seq++)){s_fault=true;return;}
    s_collected++;
    imu_transport_preview(0,xyz,s_collected,(uint32_t)(read_us/1000));
    if(s_active->count==IMU_CAPTURE_WINDOW_SAMPLES){
        imu_block_t *completed=s_active;
        completed->window_end_us=completed->window_start_us+WINDOW_US;
        imu_transport_pending_add(1);
        if(xQueueSend(s_ready,&completed,0)!=pdTRUE){
            imu_transport_pending_add(-1);s_fault=true;return;
        }
        s_active=NULL;s_window_seq++;s_window_start+=WINDOW_US;
        imu_transport_window(s_window_seq);
#if IMU_CAPTURE_TOTAL_SAMPLES > 0
        if(s_collected==IMU_CAPTURE_TOTAL_SAMPLES)imu_transport_finish_capture();
#endif
    }
}
static void inspect_sample(void *context,imu_stream_id_t stream,const int16_t xyz[3]){
    (void)context;(void)stream;(void)xyz;
}
static esp_err_t drain_fifo(void){
    uint8_t length_bytes[2],bytes[512];
    esp_err_t err=bmi270_sensor_read_registers(0x24,length_bytes,2);
    if(err!=ESP_OK)return err;
    size_t available=length_bytes[0]|((size_t)(length_bytes[1]&0x3f)<<8);
    if(!available)return ESP_OK;
    size_t n=available<sizeof(bytes)?available:sizeof(bytes);
    if((err=bmi270_sensor_read_registers(0x26,bytes,n))!=ESP_OK)return err;
    /* Inspect loss markers BEFORE callbacks can publish any window. */
    imu_fifo_result_t check=imu_fifo_parse(bytes,n,inspect_sample,NULL);
    if(check.skipped_frames || check.invalid_header)return ESP_FAIL;
    uint64_t now=(uint64_t)esp_timer_get_time();
    imu_fifo_parse(bytes,n,on_fifo_sample,&now);
    return s_fault?ESP_FAIL:ESP_OK;
}
static void stop_capture(bool fault){
    b2_reset();
    if(write_reg(0x49,0)!=ESP_OK)fault=true;
    if(s_active && s_active->count){
        ESP_LOGW(TAG,"Parada: se descartan %u muestras de ventana incompleta",s_active->count);
        start_block(s_active);
    }
    if(write_reg(0x7e,0xb0)!=ESP_OK)fault=true;
    imu_transport_capture_state(fault?3:0);
}
static void acquisition_task(void *arg){
    (void)arg;bool acquiring=false;uint32_t capture_id=UINT32_MAX;
    TickType_t wake=xTaskGetTickCount();imu_transport_capture_state(0);
    while(true){
        imu_config_t proposed;uint32_t revision;
        if(!acquiring && imu_transport_take_config(&proposed,&revision)){
            uint8_t error=imu_config_valid(&proposed)?0:1;
            if(!error && !bmi270_sensor_verify(&proposed))error=4;
            imu_transport_config_complete(&s_runtime,revision,error);
        }
        bool requested=imu_transport_capture_requested();
        if(acquiring && !requested){stop_capture(s_fault);acquiring=false;}
        if(!acquiring && requested && !s_fault){
            uint32_t next_id=imu_transport_capture_id();
            if(next_id!=capture_id){s_collected=0;s_sample_seq=0;capture_id=next_id;}
            if(!s_active && xQueueReceive(s_free,&s_active,0)!=pdTRUE){
                vTaskDelay(pdMS_TO_TICKS(10));continue;
            }
            s_window_start=esp_timer_get_time();start_block(s_active);
            b2_reset();
            if(fifo_start()!=ESP_OK){s_fault=true;imu_transport_capture_state(3);}
            else{acquiring=true;imu_transport_capture_state(1);wake=xTaskGetTickCount();}
        }
        if(!acquiring){vTaskDelay(pdMS_TO_TICKS(20));continue;}
        if(drain_fifo()!=ESP_OK){
            s_fault=true;imu_transport_finish_capture();stop_capture(true);acquiring=false;
            ESP_LOGE(TAG,"Captura detenida por error FIFO/I2C o falta de buffer; revisar antes de repetir");
        }
        vTaskDelayUntil(&wake,pdMS_TO_TICKS(10));
    }
}
uint16_t imu_output_fragment_count(const imu_block_t *b){return imu_wire_fragment_count(b);}
size_t imu_output_encode_fragment(const imu_block_t *b,uint16_t index,uint8_t *out,size_t capacity){
    return imu_wire_encode_fragment(b,s_device_id,s_boot_id,index,out,capacity);
}
void imu_output_identity(uint64_t *device,uint64_t *boot){
    if(device)*device=s_device_id;
    if(boot)*boot=s_boot_id;
}
esp_err_t imu_console_send_block(const imu_block_t *b){
    ESP_LOGI(TAG,"Aceleracion: ventana=%"PRIu32" muestras=%u fs=%u",b->window_seq,b->count,b->sample_hz);
    return ESP_OK;
}
static void output_task(void *arg){
    (void)arg;imu_block_t *b;
    while(true){
        if(xQueueReceive(s_ready,&b,portMAX_DELAY)==pdTRUE){
            esp_err_t err=imu_send_block(b); /* Retains immutable block until durable TCP ACK. */
            if(err!=ESP_OK)ESP_LOGE(TAG,"Error enviando ventana: %s",esp_err_to_name(err));
            configASSERT(xQueueSend(s_free,&b,0)==pdTRUE);imu_transport_pending_add(-1);
        }
    }
}
void imu_acquisition_start(void){
    imu_config_defaults(&s_runtime);
    ESP_ERROR_CHECK(imu_wifi_start());
    uint8_t mac[6];ESP_ERROR_CHECK(esp_efuse_mac_get_default(mac));
    for(int i=0;i<6;i++)s_device_id=(s_device_id<<8)|mac[i];
    s_boot_id=((uint64_t)esp_random()<<32)|esp_random();
    s_free=xQueueCreate(BLOCKS,sizeof(imu_block_t *));
    s_ready=xQueueCreate(BLOCKS,sizeof(imu_block_t *));configASSERT(s_free&&s_ready);
    for(int i=0;i<BLOCKS;i++){
        size_t bytes=imu_block_storage_bytes(IMU_CAPTURE_WINDOW_SAMPLES);
        s_storage[i]=heap_caps_malloc(bytes,MALLOC_CAP_INTERNAL|MALLOC_CAP_8BIT);
        configASSERT(imu_block_bind(&s_blocks[i],s_storage[i],bytes,IMU_CAPTURE_WINDOW_SAMPLES));
        imu_block_t *b=&s_blocks[i];configASSERT(xQueueSend(s_free,&b,0)==pdTRUE);
    }
    ESP_ERROR_CHECK(bmi270_sensor_start(&s_runtime));
    configASSERT(bmi270_sensor_verify(&s_runtime));
    ESP_ERROR_CHECK(write_reg(0x49,0));
    b2_init();
    ESP_ERROR_CHECK(imu_transport_init());
    ESP_ERROR_CHECK(imu_transport_wait_ready());
    configASSERT(xTaskCreatePinnedToCore(output_task,"imu_output",4096,NULL,4,NULL,0)==pdPASS);
    configASSERT(xTaskCreatePinnedToCore(acquisition_task,"imu_acquire",6144,NULL,8,NULL,1)==pdPASS);
    ESP_LOGI(TAG,"Listo: aceleracion 200 Hz, transporte %u muestras / %u ms, contrato %u; esperando START",
             IMU_CAPTURE_WINDOW_SAMPLES, IMU_CAPTURE_INTERVAL_MS, IMU_CAPTURE_CONTRACT);
}

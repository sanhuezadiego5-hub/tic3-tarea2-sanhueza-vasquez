idf_component_register(SRCS "main.c" "bmi270_sensor.c" "imu_acquisition.c" "imu_stream.c" "imu_wire.c" "imu_wifi.c" "wifi_policy.c" "imu_transport.c" "imu_config.c"
                    INCLUDE_DIRS "." "../../b2"
                    PRIV_REQUIRES esp_driver_i2c esp_timer esp_wifi esp_netif esp_event nvs_flash lwip esp_partition mbedtls
                    )
if(TIC3_B1_STREAM)
    target_compile_definitions(${COMPONENT_LIB} PUBLIC TIC3_B1_STREAM=1)
endif()

if(TIC3_B2)
    target_compile_definitions(${COMPONENT_LIB} PUBLIC TIC3_B2=1)
    target_sources(${COMPONENT_LIB} PRIVATE "b2_runtime.c" "../../b2/b2_engine.c")
set_source_files_properties("../../b2/b2_engine.c" PROPERTIES COMPILE_OPTIONS "-O3;-ffp-contract=off;-Werror=double-promotion")
endif()

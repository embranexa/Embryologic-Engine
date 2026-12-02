#include "MPU6050.h"

#include <stdio.h>
#include <stdint.h>
#include "driver/i2c.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
// #include <cstdint>

static const char *TAG = "MPU6050";
static MPUCallback user_callback = NULL;

#define I2C_MASTER_NUM       I2C_NUM_0
#define MPU6050_ADDR         0x68
#define I2C_MASTER_SDA_IO    21
#define I2C_MASTER_SCL_IO    22
#define I2C_MASTER_FREQ_HZ   100000

#define MPU6050_PWR_MGMT_1   0x6B
#define MPU6050_ACCEL_START  0x3B
#define MPU6050_GYRO_START   0x43

esp_err_t mpu6050_write_byte(uint8_t reg_addr, uint8_t data) {
    i2c_cmd_handle_t cmd = i2c_cmd_link_create();
    i2c_master_start(cmd);
    i2c_master_write_byte(cmd, (MPU6050_ADDR << 1) | I2C_MASTER_WRITE, true);
    i2c_master_write_byte(cmd, reg_addr, true);
    i2c_master_write_byte(cmd, data, true);
    i2c_master_stop(cmd);
    esp_err_t ret = i2c_master_cmd_begin(I2C_MASTER_NUM, cmd, pdMS_TO_TICKS(1000));
    i2c_cmd_link_delete(cmd);
    return ret;
}

esp_err_t mpu6050_read_bytes(uint8_t start_reg, uint8_t *buffer, size_t length) {
    i2c_cmd_handle_t cmd = i2c_cmd_link_create();
    i2c_master_start(cmd);
    i2c_master_write_byte(cmd, (MPU6050_ADDR << 1) | I2C_MASTER_WRITE, true);
    i2c_master_write_byte(cmd, start_reg, true);
    i2c_master_start(cmd); // repeated start
    i2c_master_write_byte(cmd, (MPU6050_ADDR << 1) | I2C_MASTER_READ, true);
    i2c_master_read(cmd, buffer, length, I2C_MASTER_LAST_NACK);
    i2c_master_stop(cmd);
    esp_err_t ret = i2c_master_cmd_begin(I2C_MASTER_NUM, cmd, pdMS_TO_TICKS(1000));
    i2c_cmd_link_delete(cmd);
    return ret;
}

int16_t combine_bytes(uint8_t high, uint8_t low) {
    return (int16_t)((high << 8) | low);
}

void mpu6050_task(void *pvParameters) {
    uint8_t data[14]; // 6 accel + 2 temp + 6 gyro
    while (true) {
        if (mpu6050_read_bytes(MPU6050_ACCEL_START, data, 14) == ESP_OK) {
            int16_t ax = combine_bytes(data[0], data[1]);
            int16_t ay = combine_bytes(data[2], data[3]);
            int16_t az = combine_bytes(data[4], data[5]);

            int16_t gx = combine_bytes(data[8], data[9]);
            int16_t gy = combine_bytes(data[10], data[11]);
            int16_t gz = combine_bytes(data[12], data[13]);

            char message[100];
            snprintf(message, sizeof(message), "%d,%d,%d,%d,%d,%d\n", 
                    ax, ay, az, gx, gy, gz);

            // printf("%s", message);
            user_callback(message);
        } else {
            ESP_LOGE(TAG, "Failed to read sensor data.");
        }
        vTaskDelay(pdMS_TO_TICKS(20)); // read every 500ms
    }
}

void mpu6050_read_data(MPUCallback callback) {
    user_callback = callback;

    ESP_LOGI(TAG, "Initializing I2C for MPU6050...");

    i2c_config_t conf = {};
    conf.mode = I2C_MODE_MASTER;
    conf.sda_io_num = I2C_MASTER_SDA_IO;
    conf.scl_io_num = I2C_MASTER_SCL_IO;
    conf.sda_pullup_en = GPIO_PULLUP_ENABLE;
    conf.scl_pullup_en = GPIO_PULLUP_ENABLE;
    conf.master.clk_speed = I2C_MASTER_FREQ_HZ;

    ESP_ERROR_CHECK(i2c_param_config(I2C_MASTER_NUM, &conf));
    ESP_ERROR_CHECK(i2c_driver_install(I2C_MASTER_NUM, conf.mode, 0, 0, 0));

    // Wake up MPU6050
    if (mpu6050_write_byte(MPU6050_PWR_MGMT_1, 0x00) == ESP_OK) {
        ESP_LOGI(TAG, "MPU6050 initialized and awake.");
    } else {
        ESP_LOGE(TAG, "Failed to initialize MPU6050.");
    }

    xTaskCreate(mpu6050_task, "mpu6050_task", 4096, nullptr, 5, nullptr);
}

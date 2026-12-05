// #include "I2C_Scanner.h"
#include "MPU6050.h"
#include "espnow_comm.h"
#include "esp_log.h"
#include <stdio.h>
#include <string.h>

static const char *TAG = "sender_main";

/*
// I2C Scanner callback
static void on_device_found(uint8_t address) {
    char msg[64];
    snprintf(msg, sizeof(msg), "I2C Device at 0x%02X", address);
    ESP_LOGI(TAG, "📡 Sending: %s", msg);
    espnow_send_data((uint8_t*)msg, strlen(msg) + 1);  // null-terminated
}
*/

static void on_data_read(char * data) {
    ESP_LOGI(TAG, "📡 Sending: %s", data);
    espnow_send_data((uint8_t*)data, strlen(data) + 1);  // null-terminated
}

void app_main() {
    ESP_LOGI(TAG, "🚀 Starting sender");
    espnow_init_sender();
    // start_i2c_scanner(on_device_found);
    mpu6050_read_data(on_data_read);
}

#include "I2C_Scanner.h"
#include "driver/i2c.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define I2C_MASTER_NUM      I2C_NUM_0
#define I2C_MASTER_SDA_IO   21
#define I2C_MASTER_SCL_IO   22
#define I2C_MASTER_FREQ_HZ  100000
#define I2C_TIMEOUT_MS      1000

static const char *TAG = "I2CScanner";
static I2CScanCallback user_callback = NULL;

void scan_i2c_devices() {
    for (uint8_t address = 0x03; address < 0x77; address++) {
        i2c_cmd_handle_t cmd = i2c_cmd_link_create();
        i2c_master_start(cmd);
        i2c_master_write_byte(cmd, (address << 1) | I2C_MASTER_WRITE, true);
        i2c_master_stop(cmd);
        esp_err_t result = i2c_master_cmd_begin(I2C_MASTER_NUM, cmd, pdMS_TO_TICKS(I2C_TIMEOUT_MS));
        i2c_cmd_link_delete(cmd);

        if (result == ESP_OK) {
            ESP_LOGI(TAG, "✅ Device found at 0x%02X", address);
            if (user_callback) user_callback(address);
        }
    }
}

void i2c_scanner_task(void *pvParameters) {
    while (true) {
        ESP_LOGI(TAG, "🔍 Starting I2C scan...");
        scan_i2c_devices();
        ESP_LOGI(TAG, "🕒 Scan complete. Waiting...\n");
        vTaskDelay(pdMS_TO_TICKS(2000));
    }
}

void start_i2c_scanner(I2CScanCallback callback) {
    user_callback = callback;

    i2c_config_t conf = {};
    conf.mode = I2C_MODE_MASTER;
    conf.sda_io_num = I2C_MASTER_SDA_IO;
    conf.scl_io_num = I2C_MASTER_SCL_IO;
    conf.sda_pullup_en = GPIO_PULLUP_ENABLE;
    conf.scl_pullup_en = GPIO_PULLUP_ENABLE;
    conf.master.clk_speed = I2C_MASTER_FREQ_HZ;

    ESP_ERROR_CHECK(i2c_param_config(I2C_MASTER_NUM, &conf));
    ESP_ERROR_CHECK(i2c_driver_install(I2C_MASTER_NUM, conf.mode, 0, 0, 0));

    xTaskCreate(i2c_scanner_task, "i2c_scanner_task", 4096, NULL, 5, NULL);
}

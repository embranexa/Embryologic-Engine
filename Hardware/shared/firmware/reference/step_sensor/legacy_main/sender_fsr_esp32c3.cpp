#include "espnow_comm.h"
#include "esp_log.h"
#include <stdio.h>
#include <string.h>
#include <inttypes.h>
#include "esp_adc/adc_oneshot.h"

static const char *TAG = "sender_main";

static void on_data_read(int raw0, int raw1) {
    char buffer[64];

    snprintf(buffer, sizeof(buffer), "%d,%d", raw0, raw1);

    ESP_LOGI(TAG, "📡 Sending: %s", buffer);
    espnow_send_data((uint8_t*)buffer, strlen(buffer) + 1);
}


// #define ADC_CHANNEL_0 ADC_CHANNEL_6  // GPIO34
// #define ADC_CHANNEL_1 ADC_CHANNEL_7  // GPIO35
// #define ADC_CHANNEL_0 ADC_CHANNEL_6  // GPIO34
// #define ADC_CHANNEL_1 ADC_CHANNEL_7  // GPIO35

extern "C" void app_main(void)
{
    // ESP-NOW
    ESP_LOGI(TAG, "🚀 Starting sender");
    espnow_init_sender();


    // FSR
    adc_oneshot_unit_handle_t adc_handle;

    adc_oneshot_unit_init_cfg_t init_config = {};
    init_config.unit_id = ADC_UNIT_1;
    // init_config.clk_src = ADC_RTC_CLK_SRC_DEFAULT; // ESP32 > ESP32-C3
    init_config.clk_src = ADC_DIGI_CLK_SRC_DEFAULT;
    init_config.ulp_mode = ADC_ULP_MODE_DISABLE;

    adc_oneshot_new_unit(&init_config, &adc_handle);

    adc_oneshot_chan_cfg_t config = {};
    config.bitwidth = ADC_BITWIDTH_DEFAULT;
    config.atten = ADC_ATTEN_DB_12;  // <-- updated (not deprecated)

    adc_oneshot_config_channel(adc_handle, ADC_CHANNEL_0, &config);
    adc_oneshot_config_channel(adc_handle, ADC_CHANNEL_1, &config);

    while (1) {
        int raw_0 = 0;
        adc_oneshot_read(adc_handle, ADC_CHANNEL_0, &raw_0);

        int raw_1 = 0;
        adc_oneshot_read(adc_handle, ADC_CHANNEL_1, &raw_1);

        // printf("%d | %d\n", raw_0, raw_1);

        on_data_read(raw_0, raw_1);

        vTaskDelay(pdMS_TO_TICKS(100));
    }
}

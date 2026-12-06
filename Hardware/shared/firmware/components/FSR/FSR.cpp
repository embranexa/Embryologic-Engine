#include <stdio.h>
#include <inttypes.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
// #include "esp_adc/adc_oneshot.h"

#define ADC_CHANNEL_0 ADC_CHANNEL_6  // GPIO34
#define ADC_CHANNEL_1 ADC_CHANNEL_7  // GPIO35

// Function to initialize ADC oneshot unit
adc_oneshot_unit_handle_t init_adc_unit()
{
    adc_oneshot_unit_handle_t adc_handle;
    adc_oneshot_unit_init_cfg_t init_config = {};
    init_config.unit_id = ADC_UNIT_1;
    init_config.clk_src = ADC_RTC_CLK_SRC_DEFAULT;
    init_config.ulp_mode = ADC_ULP_MODE_DISABLE;

    adc_oneshot_new_unit(&init_config, &adc_handle);
    return adc_handle;
}

// Function to configure an ADC channel
void configure_adc_channel(adc_oneshot_unit_handle_t adc_handle, adc_channel_t channel)
{
    adc_oneshot_chan_cfg_t config = {};
    config.bitwidth = ADC_BITWIDTH_DEFAULT;
    config.atten = ADC_ATTEN_DB_12;  // Updated attenuation

    adc_oneshot_config_channel(adc_handle, channel, &config);
}

// Function to read ADC value from a channel
int read_adc_channel(adc_oneshot_unit_handle_t adc_handle, adc_channel_t channel)
{
    int raw = 0;
    adc_oneshot_read(adc_handle, channel, &raw);
    return raw;
}

void fsr_reader_task(void *pvParameters) {
    fsr_task_params_t *params = (fsr_task_params_t *)pvParameters;
    adc_oneshot_unit_handle_t adc_handle = params->adc_handle;
    fsr_callback_t callback = params->callback;

    while (true) {
        int raw_0 = read_adc_channel(adc_handle, ADC_CHANNEL_0);
        int raw_1 = read_adc_channel(adc_handle, ADC_CHANNEL_1);
        if (callback) {
            callback(raw_0, raw_1);
        }
        vTaskDelay(pdMS_TO_TICKS(100));
    }
}

void start_fsr_reader_task(fsr_callback_t callback)
{
    adc_oneshot_unit_handle_t adc_handle = init_adc_unit();
    configure_adc_channel(adc_handle, ADC_CHANNEL_0);
    configure_adc_channel(adc_handle, ADC_CHANNEL_1);

    fsr_task_params_t *params = (fsr_task_params_t *)malloc(sizeof(fsr_task_params_t));
    params->adc_handle = adc_handle;
    params->callback = callback;

    xTaskCreate(fsr_reader_task, "fsr_reader_task", 4096, params, 5, NULL);
}
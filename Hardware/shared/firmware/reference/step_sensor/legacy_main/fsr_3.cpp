#include <stdio.h>
#include <inttypes.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_adc/adc_oneshot.h"

#define ADC_CHANNEL_0 ADC_CHANNfEL_6  // GPIO34
#define ADC_CHANNEL_1 ADC_CHANNEL_7  // GPIO35
#define ADC_CHANNEL_2 ADC_CHANNEL_4  // GPIO32

extern "C" void app_main(void)
{
    adc_oneshot_unit_handle_t adc_handle;

    adc_oneshot_unit_init_cfg_t init_config = {};
    init_config.unit_id = ADC_UNIT_1;
    init_config.clk_src = ADC_RTC_CLK_SRC_DEFAULT;
    init_config.ulp_mode = ADC_ULP_MODE_DISABLE;

    adc_oneshot_new_unit(&init_config, &adc_handle);

    adc_oneshot_chan_cfg_t config = {};
    config.bitwidth = ADC_BITWIDTH_DEFAULT;
    config.atten = ADC_ATTEN_DB_12;  // <-- updated (not deprecated)
    
    adc_oneshot_config_channel(adc_handle, ADC_CHANNEL_0, &config);
    adc_oneshot_config_channel(adc_handle, ADC_CHANNEL_1, &config);
    adc_oneshot_config_channel(adc_handle, ADC_CHANNEL_2, &config);

    while (1) {
        int raw_0 = 0;
        adc_oneshot_read(adc_handle, ADC_CHANNEL_0, &raw_0);

        int raw_1 = 0;
        adc_oneshot_read(adc_handle, ADC_CHANNEL_1, &raw_1);

        int raw_2 = 0;
        adc_oneshot_read(adc_handle, ADC_CHANNEL_2, &raw_2);

        printf("%d | %d | %d\n", raw_0, raw_1, raw_2);

        vTaskDelay(pdMS_TO_TICKS(100));
    }
}
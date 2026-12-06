#pragma once

#include "esp_adc/adc_oneshot.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef void (*fsr_callback_t)(int raw_0, int raw_1);

typedef struct {
    adc_oneshot_unit_handle_t adc_handle;
    fsr_callback_t callback;
} fsr_task_params_t;

adc_oneshot_unit_handle_t init_adc_unit(void);
void configure_adc_channel(adc_oneshot_unit_handle_t adc_handle, adc_channel_t channel);
int read_adc_channel(adc_oneshot_unit_handle_t adc_handle, adc_channel_t channel);
void fsr_reader_task(void *pvParameters);
void start_fsr_reader_task(fsr_callback_t callback);

#ifdef __cplusplus
}
#endif
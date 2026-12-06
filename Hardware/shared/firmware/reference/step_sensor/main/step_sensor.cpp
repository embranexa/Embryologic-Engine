// inspiration: https://github.com/Brillnova/Insole-Pressure-Sensor/blob/main/firmware/Insole_Logger_V1/Insole_Logger_V1.ino

/*
  ESP32 Insole Logger — single foot, serial only (ESP-IDF)
  --------------------------------------------------------
  Port of Brillnova/Insole-Pressure-Sensor firmware/Insole_Logger_V1.ino
  with these changes:
    - No ESP-NOW, no master/slave, no time sync (one insole only)
    - No OTA, no SD card: CSV lines go to the serial console
    - Pins remapped from the ESP32-C3 to the ESP32 (WROOM)

  Hardware:
    - CD74HC4067 16ch analog mux, SIG -> ADC pin, S0..S3 -> GPIO outputs
    - 16 FSRs on the mux channels (each in a voltage divider)

  Output (one line per frame at LOG_HZ):
    time_ms,frame_id,ch0,ch1,...,ch15
*/

#include <stdio.h>
#include <inttypes.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "driver/gpio.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"

// =================== Configuration ===================
#define FW_VERSION          "v3.1.0-single-idf"

#define LOG_HZ              20      // frame rate [Hz]
#define ADC_SETTLE_US       120     // wait after switching mux channel
#define ADC_DUMMY_WAIT_US   80      // wait around the discarded dummy read
#define ADC_AVG_SAMPLES     4       // reads averaged per channel

// =================== Hardware mapping (ESP32 WROOM) ===================
// CD74HC4067 address lines + EN (active-LOW)
#define PIN_S0      GPIO_NUM_25
#define PIN_S1      GPIO_NUM_26
#define PIN_S2      GPIO_NUM_27
#define PIN_S3      GPIO_NUM_14
#define PIN_EN      GPIO_NUM_13   // tie EN to GND and keep USE_EN=0 for always-on
#define USE_EN      0

// Mux SIG pin -> ADC1 (GPIO34 = ADC1_CHANNEL_6, input-only pin)
#define ADC_CHAN    ADC_CHANNEL_6

#define NUM_CH      16

// Logical channel 0..15 -> physical mux channel (reorder if your wiring differs)
static const uint8_t mux_map[NUM_CH] = { 0,1,2,3, 4,5,6,7, 8,9,10,11, 12,13,14,15 };

static adc_oneshot_unit_handle_t adc_handle;

// =================== Mux helpers ===================
static inline void setAddress(uint8_t ch)
{
    gpio_set_level(PIN_S0, (ch >> 0) & 1);
    gpio_set_level(PIN_S1, (ch >> 1) & 1);
    gpio_set_level(PIN_S2, (ch >> 2) & 1);
    gpio_set_level(PIN_S3, (ch >> 3) & 1);
}

static inline void muxEnable(bool on)
{
#if USE_EN
    gpio_set_level(PIN_EN, on ? 0 : 1);  // active-LOW
#else
    (void)on;
#endif
}

static inline int adcRead()
{
    int raw = 0;
    adc_oneshot_read(adc_handle, ADC_CHAN, &raw);
    return raw;
}

// One dummy read to flush the sample-and-hold, then average several reads
static int readStableADC()
{
    esp_rom_delay_us(ADC_DUMMY_WAIT_US);
    (void)adcRead();
    esp_rom_delay_us(ADC_DUMMY_WAIT_US);

    int acc = 0;
    for (int i = 0; i < ADC_AVG_SAMPLES; i++) {
        acc += adcRead();
        esp_rom_delay_us(40);
    }
    return acc / ADC_AVG_SAMPLES;
}

static int readChannel(uint8_t ch)
{
    muxEnable(false);
    setAddress(ch);
    esp_rom_delay_us(20);
    muxEnable(true);
    esp_rom_delay_us(ADC_SETTLE_US);
    return readStableADC();
}

static void readAll16(uint16_t *out)
{
    for (int i = 0; i < NUM_CH; i++) {
        out[i] = (uint16_t)readChannel(mux_map[i]);
    }
}

// =================== Init ===================
static void initGPIO()
{
    gpio_config_t io = {};
    io.pin_bit_mask = (1ULL << PIN_S0) | (1ULL << PIN_S1) |
                      (1ULL << PIN_S2) | (1ULL << PIN_S3);
#if USE_EN
    io.pin_bit_mask |= (1ULL << PIN_EN);
#endif
    io.mode = GPIO_MODE_OUTPUT;
    io.pull_up_en = GPIO_PULLUP_DISABLE;
    io.pull_down_en = GPIO_PULLDOWN_DISABLE;
    io.intr_type = GPIO_INTR_DISABLE;
    gpio_config(&io);

    muxEnable(false);
    setAddress(0);
}

static void initADC()
{
    adc_oneshot_unit_init_cfg_t init_config = {};
    init_config.unit_id = ADC_UNIT_1;
    init_config.clk_src = ADC_RTC_CLK_SRC_DEFAULT;
    init_config.ulp_mode = ADC_ULP_MODE_DISABLE;
    ESP_ERROR_CHECK(adc_oneshot_new_unit(&init_config, &adc_handle));

    adc_oneshot_chan_cfg_t config = {};
    config.bitwidth = ADC_BITWIDTH_12;
    config.atten = ADC_ATTEN_DB_12;    // ~0..3.1 V full scale
    ESP_ERROR_CHECK(adc_oneshot_config_channel(adc_handle, ADC_CHAN, &config));
}

// =================== Main ===================
extern "C" void app_main(void)
{
    initGPIO();
    initADC();

    printf("# fw=" FW_VERSION " | LOG_HZ=%d\n", LOG_HZ);
    printf("time_ms,frame_id");
    for (int i = 0; i < NUM_CH; i++) printf(",ch%d", i);
    printf("\n");

    const TickType_t period = pdMS_TO_TICKS(1000 / LOG_HZ);
    TickType_t last_wake = xTaskGetTickCount();
    uint32_t frame_id = 0;
    uint16_t vals[NUM_CH];

    while (1) {
        vTaskDelayUntil(&last_wake, period);

        uint32_t t_ms = (uint32_t)(esp_timer_get_time() / 1000);
        frame_id++;
        readAll16(vals);

        printf("%" PRIu32 ",%" PRIu32, t_ms, frame_id);
        for (int i = 0; i < NUM_CH; i++) printf(",%u", vals[i]);
        printf("\n");
    }
}

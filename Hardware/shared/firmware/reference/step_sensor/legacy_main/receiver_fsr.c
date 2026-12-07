#include "espnow_comm.h"
#include "esp_log.h"

static const char *TAG = "receiver_main";

static void on_data_recv(const uint8_t *data, int len) {
    char buffer[64];

    int copy_len = len < sizeof(buffer) - 1 ? len : sizeof(buffer) - 1;

    memcpy(buffer, data, copy_len);
    buffer[copy_len] = '\0';

    printf("%s\n", buffer);
}

static void espnow_recv_cb_wrapper(const esp_now_recv_info_t *info,
                                   const uint8_t *data,
                                   int data_len)
{
    on_data_recv(data, data_len);
}


void app_main() {
    ESP_LOGI(TAG, "🚀 Starting receiver");
    espnow_init_receiver(espnow_recv_cb_wrapper);
}

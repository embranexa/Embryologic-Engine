#include "espnow_comm.h"
#include "esp_log.h"

static const char *TAG = "receiver_main";

static void on_data_recv(const uint8_t *data, int len) {
    // ESP_LOGI(TAG, "📥 Received: %s", data);
    printf("%s", data);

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

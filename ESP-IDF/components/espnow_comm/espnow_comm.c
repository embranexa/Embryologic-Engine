#include "espnow_comm.h"
#include "nvs_flash.h"
#include <string.h>

#define TAG "ESPNOW_COMM"

// const static uint8_t peer_mac[] = {0xF4, 0x65, 0x0B, 0x56, 0x18, 0x90};
const static uint8_t peer_mac[]  = { 0xF4, 0x65, 0x0B, 0x5B, 0x10, 0xEC };

// static void on_data_sent(const uint8_t *mac_addr, esp_now_send_status_t status) {
//     ESP_LOGI(TAG, "Send Status: %s", status == ESP_NOW_SEND_SUCCESS ? "Success" : "Fail");
// }

void on_data_sent(const esp_now_send_info_t *info, esp_now_send_status_t status) {
    if (status == ESP_NOW_SEND_SUCCESS) {
        ESP_LOGI("ESPNOW", "Send success");
    } else {
        ESP_LOGW("ESPNOW", "Send failed");
    }

    // Access peer MAC if needed:
    const uint8_t *mac = info->des_addr;
    ESP_LOGI("ESPNOW", "Peer: %02X:%02X:%02X:%02X:%02X:%02X",
             mac[0], mac[1], mac[2],
             mac[3], mac[4], mac[5]);
}

/*
static void on_data_recv(const esp_now_recv_info_t *recv_info, const uint8_t *data, int len) {
    char msg[128] = {0};
    memcpy(msg, data, len);

    const uint8_t *mac = recv_info->src_addr;

    ESP_LOGI("ESPNOW_RECV", "From %02x:%02x:%02x:%02x:%02x:%02x - %s",
             mac[0], mac[1], mac[2], mac[3], mac[4], mac[5], msg);
}
*/

static void init_wifi() {
    esp_err_t err;

    // Initialize NVS — necessary before Wi-Fi init
    err = nvs_flash_init();
    if (err == ESP_ERR_NVS_NO_FREE_PAGES || err == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        // NVS partition was truncated or corrupted, erase and retry
        ESP_ERROR_CHECK(nvs_flash_erase());
        err = nvs_flash_init();
    }
    ESP_ERROR_CHECK(err);

    // Initialize TCP/IP network interface
    ESP_ERROR_CHECK(esp_netif_init());

    // Create default event loop
    ESP_ERROR_CHECK(esp_event_loop_create_default());

    // Configure and initialize Wi-Fi with default config
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));

    // Set Wi-Fi mode to Station
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));

    // Start Wi-Fi
    ESP_ERROR_CHECK(esp_wifi_start());

    // Now force Wi-Fi to channel 1 for ESPNOW communication
    ESP_ERROR_CHECK(esp_wifi_set_promiscuous(true));
    ESP_ERROR_CHECK(esp_wifi_set_channel(1, WIFI_SECOND_CHAN_NONE));
    ESP_ERROR_CHECK(esp_wifi_set_promiscuous(false));
}


void espnow_init_sender() {
    init_wifi();
    esp_now_init();
    esp_now_register_send_cb(on_data_sent);

    esp_now_peer_info_t peer = {
        .channel = 0,
        .encrypt = false,
    };

    memcpy(peer.peer_addr, peer_mac, 6);
    ESP_LOGI("ESPNOW", "Adding peer: %02X:%02X:%02X:%02X:%02X:%02X",
             peer.peer_addr[0], peer.peer_addr[1], peer.peer_addr[2],
             peer.peer_addr[3], peer.peer_addr[4], peer.peer_addr[5]);
    esp_err_t err = esp_now_add_peer(&peer);
    if (err != ESP_OK && err != ESP_ERR_ESPNOW_EXIST) {
        ESP_LOGE("ESPNOW", "Failed to add peer: %s", esp_err_to_name(err));
    }

}

void espnow_init_receiver(esp_now_recv_cb_t on_data_recv) {
    init_wifi();

    esp_err_t err = esp_now_init();
    if (err != ESP_OK) {
        ESP_LOGE("ESPNOW_COMM", "esp_now_init failed: %s", esp_err_to_name(err));
        return;
    }

    esp_now_register_recv_cb(on_data_recv);
}


esp_err_t espnow_send_data(const uint8_t *data, size_t len) {
    return esp_now_send(peer_mac, data, len);
}

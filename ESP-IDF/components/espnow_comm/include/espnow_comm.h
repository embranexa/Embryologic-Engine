// espnow_comm.h
#pragma once

#ifdef __cplusplus
extern "C" {
#endif

#include "esp_now.h"
#include "esp_wifi.h"
#include "esp_log.h"

// typedef void (*simple_recv_cb_t)(const uint8_t *data, int len);
typedef void (*esp_now_recv_cb_t)(const esp_now_recv_info_t * esp_now_info, const uint8_t *data, int data_len);


void espnow_init_sender();
void espnow_init_receiver(esp_now_recv_cb_t cb);
esp_err_t espnow_send_data(const uint8_t *data, size_t len);


#ifdef __cplusplus
}
#endif
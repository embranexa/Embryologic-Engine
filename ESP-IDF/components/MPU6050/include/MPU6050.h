#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef void (*MPUCallback)(char * data);

esp_err_t mpu6050_write_byte(uint8_t reg_addr, uint8_t data);
esp_err_t mpu6050_read_bytes(uint8_t start_reg, uint8_t *buffer, size_t length);
int16_t combine_bytes(uint8_t high, uint8_t low);
void mpu6050_task(void *pvParameters);
void mpu6050_read_data(MPUCallback callback);

#ifdef __cplusplus
}
#endif
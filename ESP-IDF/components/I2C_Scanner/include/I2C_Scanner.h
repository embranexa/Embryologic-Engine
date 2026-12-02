#pragma once

#include <stdio.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef void (*I2CScanCallback)(uint8_t address);

void start_i2c_scanner(I2CScanCallback callback);

#ifdef __cplusplus
}
#endif
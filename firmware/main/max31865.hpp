// Minimal MAX31865 SPI driver (PT100, 3-wire) for the Phase 1 temperature
// bring-up. Register logic and conversions live in max31865_logic.hpp.
//
// SPI: mode 1 (CPOL = 0, CPHA = 1), at most 5 MHz (data sheet). Address
// byte: 0Xh to read, 8Xh to write; multi-byte reads continue from the
// next register while CS stays low.
//
// The converter has its own SPI bus (SPI3), so the ADXL355 bus (SPI2) is
// electrically and logically unchanged.
#pragma once

#include <cstddef>
#include <cstdint>

#include "driver/spi_master.h"
#include "esp_err.h"
#include "max31865_logic.hpp"

namespace max31865 {

class Device {
public:
    // Adds the converter to an SPI bus that is already initialised.
    esp_err_t attach(spi_host_device_t host, int cs_gpio, int clock_hz);

    esp_err_t read(uint8_t address, uint8_t *data, size_t length);
    esp_err_t write(uint8_t address, uint8_t value);

    // Writes the base configuration and both fault thresholds, then reads
    // them back. `config_readback` gets the configuration register;
    // `ok` is true only if every register reads back as written.
    esp_err_t configure(uint8_t &config_readback, bool &ok);

    // Reads the RTD register pair and the fault status register.
    esp_err_t read_result(uint8_t &msb, uint8_t &lsb, uint8_t &fault_status);

private:
    spi_device_handle_t handle_ = nullptr;
};

}  // namespace max31865

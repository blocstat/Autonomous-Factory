#include "max31865.hpp"

#include <cstring>

namespace max31865 {

namespace {
constexpr size_t MAX_TRANSFER = 9;  // address + 8 registers
}  // namespace

esp_err_t Device::attach(spi_host_device_t host, int cs_gpio, int clock_hz) {
    spi_device_interface_config_t config = {};
    config.mode = 1;  // CPOL = 0, CPHA = 1
    config.clock_speed_hz = clock_hz;
    config.spics_io_num = cs_gpio;
    config.queue_size = 1;
    return spi_bus_add_device(host, &config, &handle_);
}

esp_err_t Device::read(uint8_t address, uint8_t *data, size_t length) {
    if (length == 0 || length + 1 > MAX_TRANSFER) {
        return ESP_ERR_INVALID_ARG;
    }
    uint8_t tx[MAX_TRANSFER] = {};
    uint8_t rx[MAX_TRANSFER] = {};
    tx[0] = static_cast<uint8_t>(address & 0x7F);
    spi_transaction_t transaction = {};
    transaction.length = (length + 1) * 8;
    transaction.tx_buffer = tx;
    transaction.rx_buffer = rx;
    const esp_err_t err = spi_device_polling_transmit(handle_, &transaction);
    if (err == ESP_OK) {
        std::memcpy(data, rx + 1, length);
    }
    return err;
}

esp_err_t Device::write(uint8_t address, uint8_t value) {
    uint8_t tx[2] = {static_cast<uint8_t>(address | reg::WRITE), value};
    spi_transaction_t transaction = {};
    transaction.length = 16;
    transaction.tx_buffer = tx;
    return spi_device_polling_transmit(handle_, &transaction);
}

esp_err_t Device::configure(uint8_t &config_readback, bool &ok) {
    ok = false;
    config_readback = 0;
    const uint16_t high = threshold_register(FAULT_HIGH_OHM);
    const uint16_t low = threshold_register(FAULT_LOW_OHM);
    const uint8_t want[7] = {
        BASE_CONFIG,
        0, 0,  // RTD registers (read-only, not compared)
        static_cast<uint8_t>(high >> 8), static_cast<uint8_t>(high & 0xFF),
        static_cast<uint8_t>(low >> 8), static_cast<uint8_t>(low & 0xFF),
    };
    esp_err_t err = write(reg::CONFIG, CONFIG_CLEAR_FAULT);
    for (uint8_t a = reg::HIGH_FAULT_MSB; err == ESP_OK && a <= reg::LOW_FAULT_MSB + 1; ++a) {
        err = write(a, want[a]);
    }
    if (err != ESP_OK) {
        return err;
    }
    uint8_t got[7] = {};
    err = read(reg::CONFIG, got, sizeof(got));
    if (err != ESP_OK) {
        return err;
    }
    config_readback = got[0];
    ok = got[0] == want[0];
    for (int a = reg::HIGH_FAULT_MSB; a <= reg::LOW_FAULT_MSB + 1; ++a) {
        ok = ok && got[a] == want[a];
    }
    return ESP_OK;
}

esp_err_t Device::read_result(uint8_t &msb, uint8_t &lsb, uint8_t &fault_status) {
    uint8_t b[7] = {};  // 01h .. 07h
    const esp_err_t err = read(reg::RTD_MSB, b, sizeof(b));
    msb = b[0];
    lsb = b[1];
    fault_status = b[6];
    return err;
}

}  // namespace max31865

// Phase 1, step 3: stream every ADXL355 sample to the host over USB.
// Temperature step: also read a PT100 through a MAX31865 once per second.
//
// What it does: checks the ADXL355 ID, then reads the sensor's FIFO every
// millisecond at the reset settings (4000 Hz output rate, 1000 Hz low-pass,
// +/-2 g) and sends every x/y/z set to the host in CRC-checked binary frames
// (format in stream_frame.hpp) on UART0, the USB-to-UART port, at 921600 baud.
// Once per second it also sends a text status line.
// If a MAX31865 answers on its own SPI bus (SPI3), the same task also
// reads the PT100 once per second, without ever waiting for a conversion,
// and sends an AF,rtd text line. The binary frames are unchanged. Without
// a MAX31865 the vibration stream runs exactly as before.
// What it does not do: store data, use Wi-Fi, or drive any output. Power the
// board from USB only.
//
// Text lines meant for scripts start with "AF,". Read the stream with
// python/scripts/capture_adxl355.py, not with idf.py monitor (binary data
// shows as garbage there).

#include <cinttypes>
#include <cstdio>
#include <cstring>

#include "adxl355.hpp"
#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "driver/uart.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "max31865.hpp"
#include "stream_frame.hpp"

// The FIFO holds 8 ms of data at 4000 Hz and the stream task reads it once
// per tick, so the tick must be 1 ms. An sdkconfig made before step 3 keeps
// the default 100 Hz: delete firmware/sdkconfig and build again.
static_assert(CONFIG_FREERTOS_HZ == 1000,
              "CONFIG_FREERTOS_HZ must be 1000: delete firmware/sdkconfig and rebuild");

namespace {

constexpr const char *TAG = "af_monitor";

// ESP32-S3 SPI2 IO_MUX pins (ESP-IDF SPI Master docs), on header J1 of the
// ESP32-S3-DevKitC-1. GPIO35-37 are avoided: octal-PSRAM modules use them.
constexpr int PIN_CS = 10;    // J1 pin 16 -> ADXL355 Pmod P1 pin 1 (CS)
constexpr int PIN_MOSI = 11;  // J1 pin 17 -> P1 pin 2 (MOSI)
constexpr int PIN_SCLK = 12;  // J1 pin 18 -> P1 pin 4 (SCLK)
constexpr int PIN_MISO = 13;  // J1 pin 19 -> P1 pin 3 (MISO)

// 8 MHz is under the ADXL355's 10 MHz limit. A full FIFO read (289 bytes)
// then takes about 0.3 ms.
constexpr int SPI_CLOCK_HZ = 8 * 1000 * 1000;

// MAX31865 (Adafruit 3328) on its own bus, SPI3 through the GPIO matrix,
// header J1 pins 5-8. The ADXL355 bus above is left as it was validated.
// CS is on GPIO15, not GPIO4: the bring-up guide offers GPIO4 (J1 pin 4)
// for the ADXL355's optional DRDY wire, and the two must never share a pin.
// GPIO15 is free on the DevKitC-1 (no 32 kHz crystal fitted).
constexpr int RTD_PIN_CS = 15;   // J1 pin 8 -> MAX31865 CS
constexpr int RTD_PIN_SCLK = 5;  // J1 pin 5 -> CLK
constexpr int RTD_PIN_MOSI = 6;  // J1 pin 6 -> SDI
constexpr int RTD_PIN_MISO = 7;  // J1 pin 7 <- SDO
constexpr int RTD_SPI_CLOCK_HZ = 1 * 1000 * 1000;  // data sheet max 5 MHz

constexpr uart_port_t STREAM_UART = UART_NUM_0;
constexpr uint32_t STREAM_BAUD = 921600;  // ~92 kB/s; the stream needs ~40 kB/s
constexpr int STREAM_UART_TX_BUFFER = 16 * 1024;
constexpr size_t SETS_PER_FRAME = 16;  // one frame about every 4 ms
constexpr int64_t STATUS_PERIOD_US = 1000 * 1000;

adxl355::Device sensor;
max31865::Device rtd;
bool rtd_ready = false;

void send(const void *data, size_t length) {
    uart_write_bytes(STREAM_UART, data, length);
}

void send_text(const char *text) { send(text, std::strlen(text)); }

bool check_ids() {
    adxl355::Ids ids = {};
    const esp_err_t err = sensor.read_ids(ids);
    char line[128];
    if (err != ESP_OK) {
        std::snprintf(line, sizeof(line), "AF,id,result=FAIL,reason=spi_error\n");
    } else {
        std::snprintf(line, sizeof(line),
                      "AF,id,devid_ad=0x%02X,devid_mst=0x%02X,partid=0x%02X,revid=0x%02X,"
                      "result=%s\n",
                      ids.devid_ad, ids.devid_mst, ids.partid, ids.revid,
                      ids.ok() ? "PASS" : "FAIL");
    }
    send_text(line);
    return err == ESP_OK && ids.ok();
}

// Sets up SPI3 and the MAX31865, and reports the register read-back
// (bench test T0). A failure only disables temperature; the vibration
// stream starts either way.
void setup_rtd() {
    spi_bus_config_t bus = {};
    bus.mosi_io_num = RTD_PIN_MOSI;
    bus.miso_io_num = RTD_PIN_MISO;
    bus.sclk_io_num = RTD_PIN_SCLK;
    bus.quadwp_io_num = -1;
    bus.quadhd_io_num = -1;
    bus.max_transfer_sz = 16;
    char line[160];
    esp_err_t err = spi_bus_initialize(SPI3_HOST, &bus, SPI_DMA_DISABLED);
    // With nothing wired, MISO would float; pulled down it reads 0x00 and
    // the read-back check fails cleanly.
    gpio_set_pull_mode(static_cast<gpio_num_t>(RTD_PIN_MISO), GPIO_PULLDOWN_ONLY);
    if (err == ESP_OK) {
        err = rtd.attach(SPI3_HOST, RTD_PIN_CS, RTD_SPI_CLOCK_HZ);
    }
    uint8_t config = 0;
    bool ok = false;
    if (err == ESP_OK) {
        err = rtd.configure(config, ok);
    }
    if (err != ESP_OK) {
        std::snprintf(line, sizeof(line), "AF,rtd_id,result=FAIL,reason=spi_error\n");
    } else {
        std::snprintf(line, sizeof(line),
                      "AF,rtd_id,config=0x%02X,expected=0x%02X,r_ref_ohm=%.1f,wires=3,"
                      "filter_hz=60,mode=one_shot_1hz,result=%s\n",
                      config, max31865::BASE_CONFIG, max31865::R_REF_OHM, ok ? "PASS" : "FAIL");
    }
    send_text(line);
    rtd_ready = err == ESP_OK && ok;
    if (!rtd_ready) {
        send_text("AF,hint,no MAX31865 answer on SPI3 (GPIO5-7, 15); temperature disabled, "
                  "vibration stream unaffected\n");
    }
}

void stream_task(void *) {
    static uint8_t fifo[3 * adxl355::FIFO_WORDS];
    static uint8_t sets[stream::SET_SIZE * (stream::MAX_SETS_PER_FRAME + adxl355::FIFO_WORDS / 3)];
    static uint8_t frame[stream::MAX_FRAME_SIZE];
    stream::FifoParser parser;

    size_t pending_sets = 0;
    uint32_t sets_sent = 0;
    uint16_t sequence = 0;
    uint8_t flags = 0;
    uint32_t overruns = 0;
    uint32_t spi_errors = 0;
    uint32_t last_dropped = 0;
    int64_t next_status_us = esp_timer_get_time() + STATUS_PERIOD_US;

    max31865::OneShotScheduler rtd_schedule;
    uint32_t rtd_spi_errors = 0;
    uint32_t rtd_readings = 0;

    sensor.start_measurement();
    const int64_t start_us = esp_timer_get_time();
    // First cycle half a second in, so it never shares a loop with the
    // once-per-second status line.
    rtd_schedule.start(start_us + 500 * 1000);
    {
        char line[160];
        std::snprintf(line, sizeof(line),
                      "AF,stream,version=%u,odr_hz=4000,lpf_hz=1000,range_g=2,"
                      "lsb_per_g=256000,sets_per_frame=%u,start_us=%" PRId64 "\n",
                      stream::VERSION, static_cast<unsigned>(SETS_PER_FRAME), start_us);
        send_text(line);
    }

    while (true) {
        uint8_t status = 0;
        uint8_t entries = 0;
        if (sensor.read_status_and_entries(status, entries) != ESP_OK) {
            ++spi_errors;
        } else {
            if (status & adxl355::STATUS_FIFO_OVR) {
                ++overruns;
                flags |= stream::FLAG_FIFO_OVERRUN;
            }
            const size_t words = (entries / 3) * 3;
            if (words > 0) {
                if (sensor.read_fifo(fifo, words) == ESP_OK) {
                    pending_sets += parser.feed(fifo, words, sets + stream::SET_SIZE * pending_sets);
                } else {
                    ++spi_errors;
                }
            }
        }
        if (parser.dropped_words() != last_dropped) {
            last_dropped = parser.dropped_words();
            flags |= stream::FLAG_WORD_DROPPED;
        }

        size_t offset = 0;
        while (pending_sets - offset >= SETS_PER_FRAME) {
            const size_t length = stream::build_frame(frame, sequence++, sets_sent,
                                                      sets + stream::SET_SIZE * offset,
                                                      SETS_PER_FRAME, flags);
            send(frame, length);
            flags = 0;
            sets_sent += SETS_PER_FRAME;
            offset += SETS_PER_FRAME;
        }
        if (offset > 0) {
            std::memmove(sets, sets + stream::SET_SIZE * offset,
                         stream::SET_SIZE * (pending_sets - offset));
            pending_sets -= offset;
        }

        const int64_t now_us = esp_timer_get_time();
        if (rtd_ready) {
            // Each action is one short SPI3 transfer (under 0.1 ms at
            // 1 MHz); the 52-55 ms conversion runs while we keep reading
            // the ADXL355 FIFO.
            using Action = max31865::OneShotScheduler::Action;
            const Action action = rtd_schedule.step(now_us);
            if (action == Action::BiasOn) {
                if (rtd.write(max31865::reg::CONFIG, max31865::CONFIG_BIAS_ON) != ESP_OK) {
                    ++rtd_spi_errors;
                }
            } else if (action == Action::StartConversion) {
                if (rtd.write(max31865::reg::CONFIG, max31865::CONFIG_START) != ESP_OK) {
                    ++rtd_spi_errors;
                }
            } else if (action == Action::ReadResult) {
                uint8_t msb = 0, lsb = 0, fault_status = 0;
                const esp_err_t err = rtd.read_result(msb, lsb, fault_status);
                if (err != ESP_OK) {
                    ++rtd_spi_errors;
                }
                const max31865::Reading r = max31865::make_reading(msb, lsb, fault_status);
                const bool any_fault = r.fault != 0 || r.fault_bit;
                // Bias off; also clear the fault latch so the next reading
                // shows whether the fault is still there.
                if (rtd.write(max31865::reg::CONFIG, any_fault ? max31865::CONFIG_CLEAR_FAULT
                                                               : max31865::CONFIG_IDLE) != ESP_OK) {
                    ++rtd_spi_errors;
                }
                ++rtd_readings;
                char line[192];
                std::snprintf(line, sizeof(line),
                              "AF,rtd,uptime_us=%" PRId64 ",n=%" PRIu32 ",code=%u,ohms=%.3f,"
                              "temp_c=%.3f,fault=0x%02X,fault_bit=%d,spi_errors=%" PRIu32 "\n",
                              now_us - start_us, rtd_readings, static_cast<unsigned>(r.code),
                              r.ohms, r.temp_c, r.fault, r.fault_bit ? 1 : 0,
                              rtd_spi_errors);
                send_text(line);
            }
        }
        if (now_us >= next_status_us) {
            next_status_us += STATUS_PERIOD_US;
            uint16_t temp_raw = 0;
            sensor.read_temperature(temp_raw);
            char line[192];
            std::snprintf(line, sizeof(line),
                          "AF,status,uptime_us=%" PRId64 ",sets=%" PRIu32 ",fifo_overruns=%" PRIu32
                          ",dropped_words=%" PRIu32 ",spi_errors=%" PRIu32 ",temp_c=%.2f\n",
                          now_us - start_us, sets_sent + static_cast<uint32_t>(pending_sets),
                          overruns, parser.dropped_words(), spi_errors,
                          adxl355::temp_c(temp_raw));
            send_text(line);
        }
        vTaskDelay(1);  // 1 ms with CONFIG_FREERTOS_HZ=1000
    }
}

}  // namespace

extern "C" void app_main(void) {
    ESP_LOGI(TAG, "ADXL355 streaming firmware; switching this port to 921600 baud for binary frames");

    // Take over UART0 for the stream. From here on, only this program writes
    // to it, so text lines and frames never interleave.
    fflush(stdout);
    ESP_ERROR_CHECK(uart_driver_install(STREAM_UART, 256, STREAM_UART_TX_BUFFER, 0, nullptr, 0));
    // The boot messages above go out at 115200; everything from here on at
    // STREAM_BAUD. The capture script skips the boot text.
    uart_wait_tx_done(STREAM_UART, pdMS_TO_TICKS(100));
    ESP_ERROR_CHECK(uart_set_baudrate(STREAM_UART, STREAM_BAUD));
    esp_log_level_set("*", ESP_LOG_NONE);

    spi_bus_config_t bus = {};
    bus.mosi_io_num = PIN_MOSI;
    bus.miso_io_num = PIN_MISO;
    bus.sclk_io_num = PIN_SCLK;
    bus.quadwp_io_num = -1;
    bus.quadhd_io_num = -1;
    bus.max_transfer_sz = 1 + 3 * adxl355::FIFO_WORDS;
    ESP_ERROR_CHECK(spi_bus_initialize(SPI2_HOST, &bus, SPI_DMA_CH_AUTO));
    ESP_ERROR_CHECK(sensor.attach(SPI2_HOST, PIN_CS, SPI_CLOCK_HZ));

    sensor.soft_reset();
    while (!check_ids()) {
        send_text("AF,hint,check 3V3 GND MISO CS wiring; retrying in 2 s\n");
        vTaskDelay(pdMS_TO_TICKS(2000));
    }
    setup_rtd();

    // Core 1, above normal priority: the FIFO holds 8 ms of data at 4000 Hz.
    xTaskCreatePinnedToCore(stream_task, "stream", 8192, nullptr, 10, nullptr, 1);
}

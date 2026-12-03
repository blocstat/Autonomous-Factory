// Pure logic for the MAX31865 RTD-to-digital converter with a PT100, kept
// free of ESP-IDF headers so it is tested on the host (firmware/test/host/).
// The Python twin is python/af_signal/rtd.py; the two must stay in step.
//
// Facts used here (MAX31865 data sheet; Adafruit 3328 guide):
//   - Registers: 00h configuration (write at 80h), 01h/02h RTD MSB/LSB,
//     03h-06h fault thresholds (write at 83h-86h), 07h fault status.
//   - Configuration bits: D7 V_BIAS on, D6 auto conversion, D5 1-shot
//     (self-clearing), D4 3-wire, D3:D2 fault detection cycle, D1 fault
//     status clear (self-clearing; write with D5, D3, D2 = 0), D0 filter
//     (0 = 60 Hz, 1 = 50 Hz).
//   - RTD register: 15-bit ratio R_RTD / R_REF in bits 15..1; bit 0 is a
//     fault flag. R_RTD = code * R_REF / 32768.
//   - 1-shot conversion: 52 to 55 ms with the 60 Hz filter.
//   - Before a 1-shot, V_BIAS must be on for 10.5 time constants of the
//     input filter plus 1 ms (Adafruit's library waits 10 ms).
//   - Adafruit 3328 reference resistor: 430 ohm, 0.1 %, marked "4300".
//   - PT100 curve: Callendar-Van Dusen, IEC 60751 coefficients.
#pragma once

#include <cmath>
#include <cstdint>

namespace max31865 {

namespace reg {
constexpr uint8_t CONFIG = 0x00;
constexpr uint8_t RTD_MSB = 0x01;
constexpr uint8_t HIGH_FAULT_MSB = 0x03;
constexpr uint8_t LOW_FAULT_MSB = 0x05;
constexpr uint8_t FAULT_STATUS = 0x07;
constexpr uint8_t WRITE = 0x80;  // OR'ed into the address for a write
}  // namespace reg

namespace cfg {
constexpr uint8_t VBIAS = 0x80;
constexpr uint8_t AUTO = 0x40;
constexpr uint8_t ONE_SHOT = 0x20;
constexpr uint8_t THREE_WIRE = 0x10;
constexpr uint8_t FAULT_CLEAR = 0x02;
constexpr uint8_t FILTER_50HZ = 0x01;
}  // namespace cfg

// Mains here is 60 Hz (Quebec): filter bit 0. 3-wire probe. Bias off,
// conversions only on request, no fault detection cycle.
constexpr uint8_t BASE_CONFIG = cfg::THREE_WIRE;
constexpr uint8_t CONFIG_BIAS_ON = BASE_CONFIG | cfg::VBIAS;
constexpr uint8_t CONFIG_START = BASE_CONFIG | cfg::VBIAS | cfg::ONE_SHOT;
constexpr uint8_t CONFIG_IDLE = BASE_CONFIG;
constexpr uint8_t CONFIG_CLEAR_FAULT = BASE_CONFIG | cfg::FAULT_CLEAR;

constexpr double R_REF_OHM = 430.0;
constexpr double R0_OHM = 100.0;  // PT100

// Callendar-Van Dusen, IEC 60751.
constexpr double CVD_A = 3.9083e-3;
constexpr double CVD_B = -5.775e-7;
constexpr double CVD_C = -4.183e-12;  // used below 0 degC only

// The bench tests stay well inside -50 .. +200 degC; outside that range
// the converter flags a fault (open or shorted probe lands far outside).
constexpr double FAULT_LOW_OHM = 80.31;    // about -50 degC
constexpr double FAULT_HIGH_OHM = 175.86;  // about +200 degC

// PT100 resistance at `t_c` degrees Celsius.
inline double cvd_ohms(double t_c) {
    double ratio = 1.0 + CVD_A * t_c + CVD_B * t_c * t_c;
    if (t_c < 0.0) {
        ratio += CVD_C * (t_c - 100.0) * t_c * t_c * t_c;
    }
    return R0_OHM * ratio;
}

// Temperature for a PT100 resistance. Exact inverse of cvd_ohms at and
// above 0 degC; below 0 the quadratic answer is refined with Newton steps
// on the full curve. Returns NaN for a non-positive or non-finite input.
inline double ohms_to_celsius(double ohms) {
    if (!(ohms > 0.0) || !std::isfinite(ohms)) {
        return NAN;
    }
    const double disc = CVD_A * CVD_A - 4.0 * CVD_B * (1.0 - ohms / R0_OHM);
    if (disc < 0.0) {
        return NAN;
    }
    double t = (-CVD_A + std::sqrt(disc)) / (2.0 * CVD_B);
    if (t < 0.0) {
        for (int i = 0; i < 8; ++i) {
            const double f = cvd_ohms(t) - ohms;
            const double h = 1e-4;
            const double slope = (cvd_ohms(t + h) - cvd_ohms(t - h)) / (2.0 * h);
            t -= f / slope;
        }
    }
    return t;
}

// 15-bit code from the two RTD register bytes; `fault` gets bit 0.
inline uint16_t rtd_code(uint8_t msb, uint8_t lsb, bool &fault) {
    fault = (lsb & 0x01) != 0;
    return static_cast<uint16_t>(((static_cast<uint16_t>(msb) << 8) | lsb) >> 1);
}

inline double code_to_ohms(uint16_t code, double r_ref = R_REF_OHM) {
    return static_cast<double>(code) * r_ref / 32768.0;
}

inline uint16_t ohms_to_code(double ohms, double r_ref = R_REF_OHM) {
    const double code = std::floor(ohms / r_ref * 32768.0 + 0.5);
    if (code <= 0.0) return 0;
    if (code >= 32767.0) return 32767;
    return static_cast<uint16_t>(code);
}

// 16-bit value for a fault threshold register pair (same layout as the
// RTD register: code in bits 15..1).
inline uint16_t threshold_register(double ohms) {
    return static_cast<uint16_t>(ohms_to_code(ohms) << 1);
}

// Fault status bits (data sheet).
namespace fault {
constexpr uint8_t HIGH_THRESHOLD = 0x80;
constexpr uint8_t LOW_THRESHOLD = 0x40;
constexpr uint8_t REFIN_HIGH = 0x20;
constexpr uint8_t REFIN_LOW_FORCE_OPEN = 0x10;
constexpr uint8_t RTDIN_LOW_FORCE_OPEN = 0x08;
constexpr uint8_t OVER_UNDER_VOLTAGE = 0x04;
constexpr uint8_t MASK = 0xFC;
}  // namespace fault

// One reading as reported on the AF,rtd line.
struct Reading {
    uint16_t code;
    double ohms;
    double temp_c;   // NaN when any fault is present
    uint8_t fault;   // fault status register, bits D7..D2
    bool fault_bit;  // bit 0 of the RTD LSB register
};

inline Reading make_reading(uint8_t msb, uint8_t lsb, uint8_t fault_status) {
    Reading r{};
    r.code = rtd_code(msb, lsb, r.fault_bit);
    r.ohms = code_to_ohms(r.code);
    r.fault = static_cast<uint8_t>(fault_status & fault::MASK);
    r.temp_c = (r.fault_bit || r.fault != 0) ? NAN : ohms_to_celsius(r.ohms);
    return r;
}

// Non-blocking 1-shot sequence, driven by the caller's clock. The stream
// task calls step() every loop (about every 1 ms) and performs the SPI
// action it returns. Nothing here waits, so the ADXL355 FIFO (8 ms deep)
// is never starved.
//
//   t0                 BiasOn          write CONFIG_BIAS_ON
//   t0 + settle        StartConversion write CONFIG_START
//   ... + conversion   ReadResult      read RTD + fault, write CONFIG_IDLE
//   t0 + period        next cycle
class OneShotScheduler {
public:
    enum class Action { None, BiasOn, StartConversion, ReadResult };

    explicit OneShotScheduler(int64_t period_us = 1000000, int64_t settle_us = 10000,
                              int64_t conversion_us = 65000)
        : period_us_(period_us), settle_us_(settle_us), conversion_us_(conversion_us) {}

    void start(int64_t now_us) {
        next_cycle_us_ = now_us;
        state_ = State::Idle;
    }

    Action step(int64_t now_us) {
        switch (state_) {
            case State::Idle:
                if (now_us < next_cycle_us_) return Action::None;
                mark_us_ = now_us;
                next_cycle_us_ += period_us_;
                if (next_cycle_us_ <= now_us) {
                    // Fell more than a period behind (stall): resynchronise
                    // instead of firing a burst of catch-up cycles.
                    next_cycle_us_ = now_us + period_us_;
                }
                state_ = State::Settling;
                return Action::BiasOn;
            case State::Settling:
                if (now_us - mark_us_ < settle_us_) return Action::None;
                mark_us_ = now_us;
                state_ = State::Converting;
                return Action::StartConversion;
            case State::Converting:
                if (now_us - mark_us_ < conversion_us_) return Action::None;
                state_ = State::Idle;
                return Action::ReadResult;
        }
        return Action::None;
    }

private:
    enum class State { Idle, Settling, Converting };
    int64_t period_us_;
    int64_t settle_us_;
    int64_t conversion_us_;
    int64_t next_cycle_us_ = 0;
    int64_t mark_us_ = 0;
    State state_ = State::Idle;
};

}  // namespace max31865

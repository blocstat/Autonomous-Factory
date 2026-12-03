// Host-side known-answer tests for the MAX31865 + PT100 logic.
// Build and run from the repository root:
//   c++ -std=c++17 -Wall -Wextra -I firmware/main firmware/test/host/test_max31865.cpp -o /tmp/test_max31865 && /tmp/test_max31865
// No hardware is involved. Reference resistances are the IEC 60751 PT100
// table values (to 0.01 ohm); register bytes are hand-made.
#include <cmath>
#include <cstdio>
#include <vector>

#include "max31865_logic.hpp"

namespace {

int failures = 0;

void expect_int(const char *name, long long got, long long want) {
    if (got != want) {
        std::printf("FAIL %s: got %lld, want %lld\n", name, got, want);
        ++failures;
    } else {
        std::printf("ok   %s\n", name);
    }
}

void expect_near(const char *name, double got, double want, double tol) {
    if (!(std::fabs(got - want) <= tol)) {
        std::printf("FAIL %s: got %.5f, want %.5f\n", name, got, want);
        ++failures;
    } else {
        std::printf("ok   %s\n", name);
    }
}

void expect_true(const char *name, bool value) {
    if (!value) {
        std::printf("FAIL %s\n", name);
        ++failures;
    } else {
        std::printf("ok   %s\n", name);
    }
}

}  // namespace

int main() {
    using namespace max31865;

    // Configuration bytes.
    expect_int("base config: 3-wire, 60 Hz, bias off", BASE_CONFIG, 0x10);
    expect_int("bias on", CONFIG_BIAS_ON, 0x90);
    expect_int("start 1-shot", CONFIG_START, 0xB0);
    expect_int("idle = bias off", CONFIG_IDLE, 0x10);
    expect_int("clear fault keeps D5,D3,D2 at 0", CONFIG_CLEAR_FAULT & 0x2C, 0x00);
    expect_int("clear fault byte", CONFIG_CLEAR_FAULT, 0x12);
    expect_int("60 Hz filter bit is 0", BASE_CONFIG & cfg::FILTER_50HZ, 0);

    // IEC 60751 table.
    struct Point { double t; double r; };
    const Point table[] = {
        {-100.0, 60.26}, {-50.0, 80.31}, {-20.0, 92.16}, {0.0, 100.00},
        {20.0, 107.79}, {25.0, 109.73}, {40.0, 115.54}, {100.0, 138.51},
        {200.0, 175.86},
    };
    for (const Point &p : table) {
        char name[64];
        std::snprintf(name, sizeof(name), "cvd_ohms(%.0f C)", p.t);
        expect_near(name, cvd_ohms(p.t), p.r, 0.006);
        std::snprintf(name, sizeof(name), "ohms_to_celsius(%.2f ohm)", p.r);
        expect_near(name, ohms_to_celsius(p.r), p.t, 0.02);
    }
    for (double t = -100.0; t <= 200.0; t += 0.5) {
        if (std::fabs(ohms_to_celsius(cvd_ohms(t)) - t) > 1e-6) {
            std::printf("FAIL round trip at %.1f C\n", t);
            ++failures;
        }
    }
    std::printf("ok   round trip -100..200 C\n");
    expect_true("non-positive ohms gives NaN", std::isnan(ohms_to_celsius(0.0)));

    // RTD register decoding: 100 ohm on 430 ohm -> 7620.47 -> code 7620.
    expect_int("ohms_to_code(100)", ohms_to_code(100.0), 7620);
    bool fb = true;
    // code 7620 << 1 = 0x3B88
    expect_int("rtd_code(0x3B, 0x88)", rtd_code(0x3B, 0x88, fb), 7620);
    expect_true("fault bit clear", !fb);
    expect_int("rtd_code with fault bit", rtd_code(0x3B, 0x89, fb), 7620);
    expect_true("fault bit set", fb);
    expect_near("code_to_ohms(7620)", code_to_ohms(7620), 99.99390, 1e-4);
    expect_near("ohm resolution (1 LSB)", code_to_ohms(1), 0.013123, 1e-6);

    Reading ok = make_reading(0x3B, 0x88, 0x00);
    expect_near("reading at 100 ohm is about 0 C", ok.temp_c, -0.0156, 0.002);
    expect_int("reading fault", ok.fault, 0);
    Reading bad = make_reading(0xFF, 0xFF, 0x80);
    expect_true("fault -> temp NaN", std::isnan(bad.temp_c));
    expect_int("fault status masked", make_reading(0x3B, 0x88, 0x83).fault, 0x80);
    expect_true("fault bit alone -> NaN", std::isnan(make_reading(0x3B, 0x89, 0x00).temp_c));

    // Fault thresholds.
    expect_int("low threshold reg", threshold_register(FAULT_LOW_OHM), ohms_to_code(80.31) << 1);
    expect_int("high threshold reg bit0 clear", threshold_register(FAULT_HIGH_OHM) & 1, 0);
    expect_true("thresholds ordered",
                threshold_register(FAULT_LOW_OHM) < threshold_register(FAULT_HIGH_OHM));

    // Scheduler: drive it with a 1 ms clock for 3.5 s.
    using A = OneShotScheduler::Action;
    OneShotScheduler s;  // 1 s period, 10 ms settle, 65 ms conversion
    s.start(0);
    std::vector<std::pair<int64_t, A>> events;
    for (int64_t t = 0; t <= 3500000; t += 1000) {
        const A a = s.step(t);
        if (a != A::None) events.push_back({t, a});
    }
    expect_int("12 actions (4 cycles) in 3.5 s", static_cast<long long>(events.size()), 12);
    if (events.size() >= 6) {
        expect_int("bias on at 0", events[0].first, 0);
        expect_true("first action BiasOn", events[0].second == A::BiasOn);
        expect_int("start at 10 ms", events[1].first, 10000);
        expect_true("second action Start", events[1].second == A::StartConversion);
        expect_int("read at 75 ms", events[2].first, 75000);
        expect_true("third action Read", events[2].second == A::ReadResult);
        expect_int("next cycle at 1 s", events[3].first, 1000000);
        expect_int("cycles do not drift", events[9].first, 3000000);
    }

    // A late caller: steps only every 7 ms. Delays are never shorter than
    // asked, and the period does not drift.
    OneShotScheduler late;
    late.start(0);
    std::vector<std::pair<int64_t, A>> ev2;
    for (int64_t t = 0; t <= 2100000; t += 7000) {
        const A a = late.step(t);
        if (a != A::None) ev2.push_back({t, a});
    }
    bool spacing_ok = true;
    for (size_t i = 0; i + 2 < ev2.size(); i += 3) {
        if (ev2[i + 1].first - ev2[i].first < 10000) spacing_ok = false;
        if (ev2[i + 2].first - ev2[i + 1].first < 65000) spacing_ok = false;
    }
    expect_true("late caller: settle and conversion never shortened", spacing_ok);
    expect_true("late caller: third cycle starts within 7 ms of 2 s",
                ev2.size() >= 7 && ev2[6].first >= 2000000 && ev2[6].first < 2007000);

    // A stall longer than a period resynchronises: no burst of cycles.
    OneShotScheduler stall;
    stall.start(0);
    stall.step(0);       // BiasOn
    stall.step(10000);   // Start
    stall.step(75000);   // Read
    expect_true("after 5 s stall: BiasOn", stall.step(5000000) == A::BiasOn);
    stall.step(5010000);
    stall.step(5075000);
    expect_true("no catch-up burst", stall.step(5100000) == A::None);
    expect_true("next cycle one period later", stall.step(6000000) == A::BiasOn);

    if (failures) {
        std::printf("%d FAILED\n", failures);
        return 1;
    }
    std::printf("all passed\n");
    return 0;
}

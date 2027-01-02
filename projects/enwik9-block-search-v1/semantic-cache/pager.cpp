// Exercise the actual flexible PPMd page pool with synthetic allocation pressure.
#include "models/ppmd_page.h"
#include <chrono>
#include <cstdio>
#include <cstdint>
#include <sys/resource.h>

using namespace ppmd_page;
constexpr uint64_t MiB = 1ULL << 20;
constexpr unsigned pages = 576 * MiB / SEITE;

static uint64_t value(unsigned page, unsigned word) {
    return ((uint64_t(page) << 32 | word) + 1) * 0x9e3779b97f4a7c15ULL;
}

int main() {
    if (start(14000 * MiB, 1024 * MiB, "ppm.page")) return 1;
    using clock = std::chrono::steady_clock;
    auto begin = clock::now();
    for (unsigned i = 0; i < pages; ++i) {
        auto* dest = xl_w(V.heap + size_t(i) * SEITE, SEITE);
        for (unsigned j = 0; j < SEITE / 8; ++j) {
            auto v = value(i, j);
            memcpy(dest + j * 8, &v, 8);
        }
    }
    // Ask the real controller to reserve room. Never allocate this 8800 MiB.
    if (!raum(8800 * MiB)) return 2;
    auto ready = clock::now();
    for (unsigned i = 0; i < pages; ++i) {
        // Coprime stride visits each page once.
        unsigned page = (i * 997u) % pages;
        auto* src = xl_a(V.heap + size_t(page) * SEITE, SEITE);
        for (unsigned j = 0; j < SEITE / 8; ++j) {
            uint64_t actual;
            memcpy(&actual, src + j * 8, 8);
            if (actual != value(page, j)) return 3;
        }
    }
    auto end = clock::now();
    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage)) return 4;
    printf("{\"reserve_kib\":%llu,\"pool_bytes\":%llu,\"announced_mib\":8800,"
           "\"changes\":%llu,\"verified_bytes\":%llu,\"resize_writes\":%llu,"
           "\"peak_rss_kib\":%ld,\"write_and_resize_s\":%.6f,\"read_s\":%.6f}\n",
           DYN_ABSTAND_KIB, V.rahmen * SEITE, V.dyn_wechsel, (unsigned long long)pages * SEITE,
           V.dyn_umzug_bytes, usage.ru_maxrss, std::chrono::duration<double>(ready-begin).count(),
           std::chrono::duration<double>(end-ready).count());
    schluss();
    return 0;
}

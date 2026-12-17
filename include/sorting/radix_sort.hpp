#pragma once

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <type_traits>
#include <vector>

#include "sorting/common.hpp"

namespace pika::sort {

template <typename UInt>
void radix_sort_lsd(UInt* data, std::size_t n) {
    static_assert(std::is_unsigned_v<UInt> && (sizeof(UInt) == 4 || sizeof(UInt) == 8),
                  "radix_sort_lsd supports uint32_t and uint64_t");
    if (n <= 1) return;
    if (n <= 32) {
        insertion_sort(data, data + n, std::less<UInt>{});
        return;
    }

    constexpr std::size_t kPasses = sizeof(UInt);
    constexpr std::size_t kRadix = 256;

    std::array<std::array<std::size_t, kRadix>, kPasses> counts{};

    for (std::size_t i = 0; i < n; ++i) {
        const UInt val = data[i];
        for (std::size_t p = 0; p < kPasses; ++p) {
            ++counts[p][(val >> (p * 8)) & 0xFFu];
        }
    }

    std::vector<UInt> buffer(n);
    UInt* src = data;
    UInt* dst = buffer.data();

    for (std::size_t p = 0; p < kPasses; ++p) {
        const auto& c = counts[p];
        const std::size_t shift = p * 8;

        const std::size_t first_bucket = (src[0] >> shift) & 0xFFu;
        if (c[first_bucket] == n) continue;

        std::array<std::size_t, kRadix> offsets{};
        std::size_t sum = 0;
        for (std::size_t b = 0; b < kRadix; ++b) {
            offsets[b] = sum;
            sum += c[b];
        }

        for (std::size_t i = 0; i < n; ++i) {
            const UInt v = src[i];
            const std::size_t bucket = (v >> shift) & 0xFFu;
            dst[offsets[bucket]++] = v;
        }
        std::swap(src, dst);
    }

    if (src != data) {
        std::copy(src, src + n, data);
    }
}

template <typename UInt>
void radix_sort_lsd_tracked(Tracked<UInt>* data, std::size_t n) {
    if (n <= 1) return;
    if (n <= 32) {
        insertion_sort(data, data + n, TrackedLess{});
        return;
    }

    constexpr std::size_t kPasses = sizeof(UInt);
    constexpr std::size_t kRadix = 256;
    std::array<std::array<std::size_t, kRadix>, kPasses> counts{};

    for (std::size_t i = 0; i < n; ++i) {
        const UInt val = data[i].value;
        for (std::size_t p = 0; p < kPasses; ++p) {
            ++counts[p][(val >> (p * 8)) & 0xFFu];
        }
    }

    std::vector<Tracked<UInt>> buffer(n);
    Tracked<UInt>* src = data;
    Tracked<UInt>* dst = buffer.data();

    for (std::size_t p = 0; p < kPasses; ++p) {
        const auto& c = counts[p];
        const std::size_t shift = p * 8;
        const std::size_t first_bucket = (src[0].value >> shift) & 0xFFu;
        if (c[first_bucket] == n) continue;

        std::array<std::size_t, kRadix> offsets{};
        std::size_t sum = 0;
        for (std::size_t b = 0; b < kRadix; ++b) {
            offsets[b] = sum;
            sum += c[b];
        }

        for (std::size_t i = 0; i < n; ++i) {
            const std::size_t bucket = (src[i].value >> shift) & 0xFFu;
            dst[offsets[bucket]++] = std::move(src[i]);
        }
        std::swap(src, dst);
    }

    if (src != data) {
        std::move(src, src + n, data);
    }
}

}  // namespace pika::sort

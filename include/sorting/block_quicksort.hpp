#pragma once

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>
#include <iterator>
#include <utility>

#include "sorting/common.hpp"

namespace pika::sort {

namespace detail {

template <std::size_t BlockSize, bool Branchless, typename RandomIt, typename Compare>
RandomIt block_partition(RandomIt first, RandomIt last, Compare comp) {
    auto pivot = std::move(*first);
    auto l = first + 1;
    auto r = last;

    std::array<std::uint16_t, BlockSize> offsets_l;
    std::array<std::uint16_t, BlockSize> offsets_r;
    std::size_t start_l = 0, num_l = 0;
    std::size_t start_r = 0, num_r = 0;

    while (static_cast<std::size_t>(r - l) > 2 * BlockSize) {
        if (num_l == 0) {
            start_l = 0;
            for (std::size_t j = 0; j < BlockSize; ++j) {
                if constexpr (Branchless) {
                    offsets_l[num_l] = static_cast<std::uint16_t>(j);
                    num_l += static_cast<std::size_t>(!comp(l[j], pivot));
                } else {
                    if (!comp(l[j], pivot)) {
                        offsets_l[num_l++] = static_cast<std::uint16_t>(j);
                    }
                }
            }
        }
        if (num_r == 0) {
            start_r = 0;
            for (std::size_t j = 0; j < BlockSize; ++j) {
                if constexpr (Branchless) {
                    offsets_r[num_r] = static_cast<std::uint16_t>(j);
                    num_r += static_cast<std::size_t>(!comp(pivot, *(r - 1 - j)));
                } else {
                    if (!comp(pivot, *(r - 1 - j))) {
                        offsets_r[num_r++] = static_cast<std::uint16_t>(j);
                    }
                }
            }
        }

        const std::size_t num = std::min(num_l, num_r);
        if (num > 0) {
            auto tmp = std::move(l[offsets_l[start_l]]);
            l[offsets_l[start_l]] = std::move(*(r - 1 - offsets_r[start_r]));
            for (std::size_t k = 1; k < num; ++k) {
                *(r - 1 - offsets_r[start_r + k - 1]) = std::move(l[offsets_l[start_l + k]]);
                l[offsets_l[start_l + k]] = std::move(*(r - 1 - offsets_r[start_r + k]));
            }
            *(r - 1 - offsets_r[start_r + num - 1]) = std::move(tmp);

            num_l -= num;
            num_r -= num;
            start_l += num;
            start_r += num;
        }
        if (num_l == 0) l += BlockSize;
        if (num_r == 0) r -= BlockSize;
    }

    while (true) {
        while (l < r && comp(*l, pivot)) ++l;
        while (l < r && comp(pivot, *(r - 1))) --r;
        if (l >= r) break;
        --r;
        std::iter_swap(l, r);
        ++l;
    }

    *first = std::move(*(l - 1));
    *(l - 1) = std::move(pivot);
    return l - 1;
}

template <std::size_t BlockSize, bool Branchless, typename RandomIt, typename Compare>
void block_quicksort_impl(RandomIt first, RandomIt last, Compare comp, int depth_limit, std::ptrdiff_t cutoff) {
    while (last - first > cutoff) {
        if (depth_limit == 0) {
            heapsort_fallback(first, last, comp);
            return;
        }
        --depth_limit;

        select_pivot_ninther(first, last, comp);
        auto mid = block_partition<BlockSize, Branchless>(first, last, comp);

        if (mid - first < last - (mid + 1)) {
            block_quicksort_impl<BlockSize, Branchless>(first, mid, comp, depth_limit, cutoff);
            first = mid + 1;
        } else {
            block_quicksort_impl<BlockSize, Branchless>(mid + 1, last, comp, depth_limit, cutoff);
            last = mid;
        }
    }
    if (last - first > 1) {
        insertion_sort(first, last, comp);
    }
}

}  // namespace detail

template <std::size_t BlockSize = 128, bool Branchless = true, typename RandomIt, typename Compare = std::less<>>
void block_quicksort(RandomIt first, RandomIt last, Compare comp = Compare{}, std::ptrdiff_t cutoff = 24) {
    auto n = last - first;
    if (n <= 1) return;
    detail::block_quicksort_impl<BlockSize, Branchless>(first, last, comp, 2 * floor_log2(n) + 4, cutoff);
}

}  // namespace pika::sort

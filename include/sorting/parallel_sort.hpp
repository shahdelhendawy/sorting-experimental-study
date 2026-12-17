#pragma once

#include <algorithm>
#include <cstddef>
#include <functional>

#ifdef _OPENMP
#include <omp.h>
#endif

#include "sorting/block_quicksort.hpp"
#include "sorting/common.hpp"

namespace pika::sort {

namespace detail {

template <std::size_t BlockSize, typename RandomIt, typename Compare>
void parallel_block_quicksort_task(RandomIt first, RandomIt last, Compare comp,
                                   int depth_limit, std::ptrdiff_t seq_threshold) {
    const auto n = last - first;
    if (n <= seq_threshold) {
        block_quicksort<BlockSize, true>(first, last, comp);
        return;
    }
    if (depth_limit <= 0) {
        heapsort_fallback(first, last, comp);
        return;
    }

    select_pivot_ninther(first, last, comp);
    auto mid = block_partition<BlockSize, true>(first, last, comp);

#ifdef _OPENMP
#pragma omp task shared(comp) firstprivate(first, mid, depth_limit, seq_threshold) if (mid - first > seq_threshold)
    parallel_block_quicksort_task<BlockSize>(first, mid, comp, depth_limit - 1, seq_threshold);

    parallel_block_quicksort_task<BlockSize>(mid + 1, last, comp, depth_limit - 1, seq_threshold);
#pragma omp taskwait
#else
    parallel_block_quicksort_task<BlockSize>(first, mid, comp, depth_limit - 1, seq_threshold);
    parallel_block_quicksort_task<BlockSize>(mid + 1, last, comp, depth_limit - 1, seq_threshold);
#endif
}

}  // namespace detail

template <std::size_t BlockSize = 128, typename RandomIt, typename Compare = std::less<>>
void parallel_block_quicksort(RandomIt first, RandomIt last, int num_threads, Compare comp = Compare{}) {
    const auto n = last - first;
    if (n <= 1) return;
    if (num_threads <= 1 || n < 32768) {
        block_quicksort<BlockSize, true>(first, last, comp);
        return;
    }

    const std::ptrdiff_t seq_threshold = std::max<std::ptrdiff_t>(16384, n / (num_threads * 16));
    const int depth_limit = 2 * floor_log2(n) + 4;

#ifdef _OPENMP
#pragma omp parallel num_threads(num_threads)
    {
#pragma omp single nowait
        {
            detail::parallel_block_quicksort_task<BlockSize>(first, last, comp, depth_limit, seq_threshold);
        }
    }
#else
    (void)num_threads;
    block_quicksort<BlockSize, true>(first, last, comp);
#endif
}

}  // namespace pika::sort

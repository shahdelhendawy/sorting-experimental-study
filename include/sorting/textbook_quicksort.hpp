#pragma once

#include <algorithm>
#include <cstddef>
#include <iterator>
#include <vector>

#include "sorting/common.hpp"

namespace pika::sort {

namespace detail {

template <typename RandomIt, typename Compare>
void textbook_quicksort_impl(RandomIt first, RandomIt last, Compare comp, int depth_limit, std::ptrdiff_t cutoff) {
    while (last - first > cutoff) {
        if (depth_limit == 0) {
            heapsort_fallback(first, last, comp);
            return;
        }
        --depth_limit;

        select_pivot_median3(first, last, comp);
        auto pivot = std::move(*first);
        auto l = first + 1;
        auto r = last;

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
        auto mid = l - 1;

        if (mid - first < last - (mid + 1)) {
            textbook_quicksort_impl(first, mid, comp, depth_limit, cutoff);
            first = mid + 1;
        } else {
            textbook_quicksort_impl(mid + 1, last, comp, depth_limit, cutoff);
            last = mid;
        }
    }
    if (last - first > 1) {
        insertion_sort(first, last, comp);
    }
}

template <typename RandomIt, typename BufIt, typename Compare>
void mergesort_impl(RandomIt first, RandomIt last, BufIt buf, Compare comp, std::ptrdiff_t cutoff) {
    auto n = last - first;
    if (n <= cutoff) {
        insertion_sort(first, last, comp);
        return;
    }
    auto mid = first + (n >> 1);
    mergesort_impl(first, mid, buf, comp, cutoff);
    mergesort_impl(mid, last, buf, comp, cutoff);

    if (!comp(*mid, *(mid - 1))) return;

    auto left_len = mid - first;
    std::move(first, mid, buf);
    auto l = buf;
    auto l_end = buf + left_len;
    auto r = mid;
    auto out = first;
    while (l != l_end && r != last) {
        if (comp(*r, *l)) {
            *out++ = std::move(*r++);
        } else {
            *out++ = std::move(*l++);
        }
    }
    if (l != l_end) {
        std::move(l, l_end, out);
    }
}

}  // namespace detail

template <typename RandomIt, typename Compare = std::less<>>
void textbook_quicksort(RandomIt first, RandomIt last, Compare comp = Compare{}, std::ptrdiff_t cutoff = 16) {
    auto n = last - first;
    if (n <= 1) return;
    detail::textbook_quicksort_impl(first, last, comp, 2 * floor_log2(n) + 2, cutoff);
}

template <typename RandomIt, typename Compare = std::less<>>
void textbook_mergesort(RandomIt first, RandomIt last, Compare comp = Compare{}, std::ptrdiff_t cutoff = 16) {
    using ValueType = typename std::iterator_traits<RandomIt>::value_type;
    auto n = last - first;
    if (n <= 1) return;
    std::vector<ValueType> buffer(static_cast<std::size_t>(n / 2 + 1));
    detail::mergesort_impl(first, last, buffer.begin(), comp, cutoff);
}

}  // namespace pika::sort

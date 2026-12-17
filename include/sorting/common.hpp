#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <iterator>
#include <utility>

namespace pika::sort {

struct OpStats {
    uint64_t comparisons = 0;
    uint64_t moves = 0;

    void reset() noexcept {
        comparisons = 0;
        moves = 0;
    }
};

// Wrapper used ONLY in non-timed instrumented passes to measure exact comparisons and moves.
template <typename T>
struct Tracked {
    T value;
    inline static OpStats* stats = nullptr;

    Tracked() noexcept : value{} {}
    explicit Tracked(T v) noexcept : value(std::move(v)) {}

    Tracked(const Tracked& other) noexcept : value(other.value) {
        if (stats) ++stats->moves;
    }
    Tracked(Tracked&& other) noexcept : value(std::move(other.value)) {
        if (stats) ++stats->moves;
    }
    Tracked& operator=(const Tracked& other) noexcept {
        value = other.value;
        if (stats) ++stats->moves;
        return *this;
    }
    Tracked& operator=(Tracked&& other) noexcept {
        value = std::move(other.value);
        if (stats) ++stats->moves;
        return *this;
    }

    bool operator<(const Tracked& other) const noexcept {
        if (stats) ++stats->comparisons;
        return value < other.value;
    }
    bool operator==(const Tracked& other) const noexcept {
        return value == other.value;
    }
};

struct TrackedLess {
    template <typename T>
    bool operator()(const T& a, const T& b) const noexcept {
        return a < b;
    }
};

template <typename RandomIt, typename Compare>
inline void insertion_sort(RandomIt first, RandomIt last, Compare comp) {
    if (first == last) return;
    for (auto it = first + 1; it != last; ++it) {
        auto key = std::move(*it);
        auto j = it;
        while (j != first && comp(key, *(j - 1))) {
            *j = std::move(*(j - 1));
            --j;
        }
        *j = std::move(key);
    }
}

template <typename RandomIt, typename Compare>
inline void sort3(RandomIt a, RandomIt b, RandomIt c, Compare comp) {
    if (comp(*b, *a)) std::iter_swap(a, b);
    if (comp(*c, *b)) std::iter_swap(b, c);
    if (comp(*b, *a)) std::iter_swap(a, b);
}

template <typename RandomIt, typename Compare>
inline void select_pivot_median3(RandomIt first, RandomIt last, Compare comp) {
    auto n = last - first;
    auto mid = first + (n >> 1);
    sort3(first, mid, last - 1, comp);
    std::iter_swap(first, mid);
}

template <typename RandomIt, typename Compare>
inline void select_pivot_ninther(RandomIt first, RandomIt last, Compare comp) {
    auto n = last - first;
    if (n < 128) {
        select_pivot_median3(first, last, comp);
        return;
    }
    auto step = n / 8;
    auto m1 = first + step;
    auto m2 = first + 4 * step;
    auto m3 = last - 1 - step;
    sort3(first, m1, first + 2 * step, comp);
    sort3(first + 3 * step, m2, first + 5 * step, comp);
    sort3(last - 1 - 2 * step, m3, last - 1, comp);
    sort3(m1, m2, m3, comp);
    std::iter_swap(first, m2);
}

template <typename RandomIt, typename Compare>
inline void heapsort_fallback(RandomIt first, RandomIt last, Compare comp) {
    std::make_heap(first, last, comp);
    std::sort_heap(first, last, comp);
}

inline int floor_log2(std::ptrdiff_t n) noexcept {
    int r = 0;
    while (n > 1) {
        n >>= 1;
        ++r;
    }
    return r;
}

}  // namespace pika::sort

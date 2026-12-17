#pragma once

#include <algorithm>
#include <cstddef>
#include <iterator>
#include <utility>

#include "sorting/common.hpp"

namespace pika::sort {

namespace detail {

template <typename RandomIt, typename Compare>
void dual_pivot_quicksort_impl(RandomIt first, RandomIt last, Compare comp, int depth_limit, std::ptrdiff_t cutoff) {
    while (last - first > cutoff) {
        if (depth_limit == 0) {
            heapsort_fallback(first, last, comp);
            return;
        }
        --depth_limit;

        auto n = last - first;
        if (n < 7) {
            if (comp(*(last - 1), *first)) {
                std::iter_swap(first, last - 1);
            }
        } else {
            auto seventh = n / 7;
            auto e3 = first + (n >> 1);
            auto e2 = e3 - seventh;
            auto e1 = e2 - seventh;
            auto e4 = e3 + seventh;
            auto e5 = e4 + seventh;

            auto sort5 = [&](RandomIt a, RandomIt b, RandomIt c, RandomIt d, RandomIt e) {
                if (comp(*b, *a)) std::iter_swap(a, b);
                if (comp(*c, *b)) {
                    std::iter_swap(b, c);
                    if (comp(*b, *a)) std::iter_swap(a, b);
                }
                if (comp(*d, *c)) {
                    std::iter_swap(c, d);
                    if (comp(*c, *b)) {
                        std::iter_swap(b, c);
                        if (comp(*b, *a)) std::iter_swap(a, b);
                    }
                }
                if (comp(*e, *d)) {
                    std::iter_swap(d, e);
                    if (comp(*d, *c)) {
                        std::iter_swap(c, d);
                        if (comp(*c, *b)) {
                            std::iter_swap(b, c);
                            if (comp(*b, *a)) std::iter_swap(a, b);
                        }
                    }
                }
            };
            sort5(e1, e2, e3, e4, e5);

            std::iter_swap(first, e2);
            std::iter_swap(last - 1, e4);
        }

        auto p1 = std::move(*first);
        auto p2 = std::move(*(last - 1));

        auto lt = first + 1;
        auto gt = last - 2;
        auto k = lt;

        if (!comp(p1, p2)) {
            while (k <= gt) {
                if (comp(*k, p1)) {
                    std::iter_swap(k, lt);
                    ++lt;
                    ++k;
                } else if (comp(p1, *k)) {
                    std::iter_swap(k, gt);
                    --gt;
                } else {
                    ++k;
                }
            }
            *first = std::move(*(lt - 1));
            *(lt - 1) = std::move(p1);
            *(last - 1) = std::move(*(gt + 1));
            *(gt + 1) = std::move(p2);

            if ((lt - 1) - first < last - (gt + 2)) {
                dual_pivot_quicksort_impl(first, lt - 1, comp, depth_limit, cutoff);
                first = gt + 2;
            } else {
                dual_pivot_quicksort_impl(gt + 2, last, comp, depth_limit, cutoff);
                last = lt - 1;
            }
        } else {
            while (k <= gt) {
                if (comp(*k, p1)) {
                    std::iter_swap(k, lt);
                    ++lt;
                } else if (comp(p2, *k)) {
                    while (k < gt && comp(p2, *gt)) {
                        --gt;
                    }
                    std::iter_swap(k, gt);
                    --gt;
                    if (comp(*k, p1)) {
                        std::iter_swap(k, lt);
                        ++lt;
                    }
                }
                ++k;
            }

            --lt;
            ++gt;
            *first = std::move(*lt);
            *lt = std::move(p1);
            *(last - 1) = std::move(*gt);
            *gt = std::move(p2);

            auto s1 = lt - first;
            auto s2 = gt - (lt + 1);
            auto s3 = last - (gt + 1);

            if (s1 >= s2 && s1 >= s3) {
                dual_pivot_quicksort_impl(lt + 1, gt, comp, depth_limit, cutoff);
                dual_pivot_quicksort_impl(gt + 1, last, comp, depth_limit, cutoff);
                last = lt;
            } else if (s2 >= s1 && s2 >= s3) {
                dual_pivot_quicksort_impl(first, lt, comp, depth_limit, cutoff);
                dual_pivot_quicksort_impl(gt + 1, last, comp, depth_limit, cutoff);
                first = lt + 1;
                last = gt;
            } else {
                dual_pivot_quicksort_impl(first, lt, comp, depth_limit, cutoff);
                dual_pivot_quicksort_impl(lt + 1, gt, comp, depth_limit, cutoff);
                first = gt + 1;
            }
        }
    }
    if (last - first > 1) {
        insertion_sort(first, last, comp);
    }
}

}  // namespace detail

template <typename RandomIt, typename Compare = std::less<>>
void dual_pivot_quicksort(RandomIt first, RandomIt last, Compare comp = Compare{}, std::ptrdiff_t cutoff = 24) {
    auto n = last - first;
    if (n <= 1) return;
    detail::dual_pivot_quicksort_impl(first, last, comp, 2 * floor_log2(n) + 4, cutoff);
}

}  // namespace pika::sort

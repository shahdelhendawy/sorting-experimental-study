#include <algorithm>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <parallel/algorithm>
#include <random>
#include <string>
#include <vector>

#include "sorting/block_quicksort.hpp"
#include "sorting/common.hpp"
#include "sorting/datasets.hpp"
#include "sorting/dual_pivot_quicksort.hpp"
#include "sorting/parallel_sort.hpp"
#include "sorting/radix_sort.hpp"
#include "sorting/textbook_quicksort.hpp"

using namespace pika::sort;
using namespace pika::datasets;

namespace {

template <typename T, typename SortFn>
void verify_case(const std::string& alg_name, const std::string& case_name,
                 const std::vector<T>& input, SortFn fn) {
    std::vector<T> expected = input;
    std::sort(expected.begin(), expected.end());

    std::vector<T> actual = input;
    fn(actual);

    if (actual != expected) {
        std::cerr << "FAIL [" << alg_name << "] on case '" << case_name
                  << "' (n=" << input.size() << ")\n";
        std::exit(1);
    }
}

template <typename UInt>
void run_all_algorithms(const std::string& case_name, const std::vector<UInt>& input) {
    verify_case("textbook_quicksort", case_name, input,
                [](auto& v) { textbook_quicksort(v.begin(), v.end()); });
    verify_case("textbook_mergesort", case_name, input,
                [](auto& v) { textbook_mergesort(v.begin(), v.end()); });
    verify_case("block_quicksort_B64", case_name, input,
                [](auto& v) { block_quicksort<64, true>(v.begin(), v.end()); });
    verify_case("block_quicksort_B128", case_name, input,
                [](auto& v) { block_quicksort<128, true>(v.begin(), v.end()); });
    verify_case("block_quicksort_branching_B128", case_name, input,
                [](auto& v) { block_quicksort<128, false>(v.begin(), v.end()); });
    verify_case("dual_pivot_quicksort", case_name, input,
                [](auto& v) { dual_pivot_quicksort(v.begin(), v.end()); });
    verify_case("dual_pivot_quicksort_cutoff1", case_name, input,
                [](auto& v) { dual_pivot_quicksort(v.begin(), v.end(), std::less<>{}, 1); });
    verify_case("radix_sort_lsd", case_name, input,
                [](auto& v) { radix_sort_lsd(v.data(), v.size()); });
    verify_case("parallel_block_quicksort_4t", case_name, input,
                [](auto& v) { parallel_block_quicksort<128>(v.begin(), v.end(), 4); });
    verify_case("gnu_parallel_sort_4t", case_name, input,
                [](auto& v) {
                    omp_set_num_threads(4);
                    __gnu_parallel::sort(v.begin(), v.end());
                });
}

}  // namespace

int main() {
    std::cout << "Running correctness test suite for Team Pika sorting algorithms...\n";
    int test_count = 0;

    // 1. Edge cases (uint32_t and uint64_t)
    const std::vector<std::vector<std::uint32_t>> edge_u32 = {
        {},
        {42},
        {1, 2},
        {2, 1},
        {5, 5},
        {3, 1, 2},
        {7, 7, 7, 7, 7, 7, 7, 7},
        {0, 0xFFFFFFFFu, 1, 0x80000000u, 0x7FFFFFFFu, 0, 0xFFFFFFFFu},
    };
    for (std::size_t i = 0; i < edge_u32.size(); ++i) {
        run_all_algorithms("edge_u32_" + std::to_string(i), edge_u32[i]);
        ++test_count;
    }

    // 2. Sizes around BlockSize=128 and 2*BlockSize=256 boundaries
    for (std::size_t n : {0, 1, 2, 3, 15, 16, 17, 23, 24, 25, 63, 64, 65,
                          127, 128, 129, 255, 256, 257, 258, 511, 512, 513, 1024, 4096, 50000}) {
        auto v32 = generate<std::uint32_t>(Distribution::Uniform, n, 1000 + n);
        run_all_algorithms("boundary_uniform_u32_" + std::to_string(n), v32);
        auto v64 = generate<std::uint64_t>(Distribution::Uniform, n, 2000 + n);
        run_all_algorithms("boundary_uniform_u64_" + std::to_string(n), v64);
        test_count += 2;
    }

    // 3. All distributions at n=10000
    for (Distribution d : {Distribution::Uniform, Distribution::NearlySorted,
                           Distribution::ReverseSorted, Distribution::OrganPipe,
                           Distribution::FewUnique, Distribution::Zipfian,
                           Distribution::RealDict}) {
        auto v64 = generate<std::uint64_t>(d, 10000, 777, "datasets/dict_u64.bin");
        run_all_algorithms("dist_u64_" + to_string(d), v64);
        auto v32 = generate<std::uint32_t>(d, 10000, 777, "datasets/dict_u32.bin");
        run_all_algorithms("dist_u32_" + to_string(d), v32);
        test_count += 2;
    }

    // 4. Randomized fuzzing (60 random sizes and seeds)
    std::mt19937_64 rng(20261216);
    for (int iter = 0; iter < 60; ++iter) {
        const std::size_t n = (rng() % 5000) + 1;
        auto v32 = generate<std::uint32_t>(Distribution::Uniform, n, rng());
        run_all_algorithms("fuzz_u32_" + std::to_string(iter), v32);
        ++test_count;
    }

    // 5. Instrumented Tracked<uint64_t> consistency check
    {
        auto raw = generate<std::uint64_t>(Distribution::Uniform, 2000, 999);
        std::vector<Tracked<std::uint64_t>> tv;
        tv.reserve(raw.size());
        for (auto x : raw) tv.emplace_back(x);
        OpStats stats;
        Tracked<std::uint64_t>::stats = &stats;
        block_quicksort<128, true>(tv.begin(), tv.end(), TrackedLess{});
        Tracked<std::uint64_t>::stats = nullptr;
        assert(stats.comparisons > 0 && stats.moves > 0);
        for (std::size_t i = 1; i < tv.size(); ++i) {
            assert(!(tv[i].value < tv[i - 1].value));
        }
        ++test_count;
    }

    std::cout << "ALL " << test_count << " CORRECTNESS SUITES (x9 algorithms each) PASSED!\n";
    return 0;
}

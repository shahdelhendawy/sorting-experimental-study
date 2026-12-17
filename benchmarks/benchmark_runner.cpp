#include <algorithm>
#include <chrono>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <parallel/algorithm>
#include <sstream>
#include <string>
#include <sys/resource.h>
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

template <typename T>
inline void do_not_optimize(const T& val) {
    asm volatile("" : : "r,m"(val) : "memory");
}

template <typename Fn>
double measure_ms(Fn&& fn) {
    const auto t0 = std::chrono::steady_clock::now();
    fn();
    const auto t1 = std::chrono::steady_clock::now();
    return std::chrono::duration<double, std::milli>(t1 - t0).count();
}

template <typename UInt, typename SortFn>
void run_timed_trials(std::ofstream& csv, const std::string& experiment,
                      const std::string& alg_name, const std::string& key_type,
                      Distribution dist, std::size_t n, int threads, int param,
                      int warmups, int reps, SortFn&& sorter) {
    std::vector<UInt> work;
    work.reserve(n);

    // Warmup on rep 0 seed
    {
        auto base = generate<UInt>(dist, n, 42000ULL + static_cast<std::uint64_t>(n),
                                   sizeof(UInt) == 8 ? "datasets/dict_u64.bin" : "datasets/dict_u32.bin");
        for (int w = 0; w < warmups; ++w) {
            work = base;
            sorter(work);
            do_not_optimize(work.front());
        }
    }

    for (int rep = 0; rep < reps; ++rep) {
        const std::uint64_t seed = 100000ULL + static_cast<std::uint64_t>(rep) * 7919ULL + static_cast<std::uint64_t>(n);
        auto base = generate<UInt>(dist, n, seed,
                                   sizeof(UInt) == 8 ? "datasets/dict_u64.bin" : "datasets/dict_u32.bin");
        work = base;

        const double ms = measure_ms([&]() { sorter(work); });
        do_not_optimize(work.front());
        do_not_optimize(work.back());

        if (!std::is_sorted(work.begin(), work.end())) {
            std::cerr << "ERROR: unsorted output for " << alg_name << " n=" << n << "\n";
            std::exit(2);
        }

        const double ns_per_elem = (ms * 1.0e6) / static_cast<double>(n);
        csv << experiment << "," << alg_name << "," << key_type << ","
            << to_string(dist) << "," << n << "," << threads << "," << param << ","
            << rep << "," << seed << "," << std::fixed << std::setprecision(6)
            << ms << "," << ns_per_elem << "\n";
    }
}

template <typename UInt>
void run_scaling_for_type(std::ofstream& csv, const std::string& key_type) {
    const std::vector<std::size_t> sizes = {
        1024, 2048, 4096, 8192, 16384, 32768, 65536,
        131072, 262144, 524288, 1048576, 2097152, 4194304, 8388608
    };

    for (std::size_t n : sizes) {
        const int reps = (n >= 4194304) ? 7 : 9;
        const int warmups = (n >= 4194304) ? 1 : 2;
        std::cout << "  [scaling] " << key_type << " n=" << n << std::endl;

        run_timed_trials<UInt>(csv, "scaling", "textbook_quicksort", key_type, Distribution::Uniform, n, 1, 16, warmups, reps,
                               [](auto& v) { textbook_quicksort(v.begin(), v.end()); });
        run_timed_trials<UInt>(csv, "scaling", "textbook_mergesort", key_type, Distribution::Uniform, n, 1, 16, warmups, reps,
                               [](auto& v) { textbook_mergesort(v.begin(), v.end()); });
        run_timed_trials<UInt>(csv, "scaling", "std_sort", key_type, Distribution::Uniform, n, 1, 0, warmups, reps,
                               [](auto& v) { std::sort(v.begin(), v.end()); });
        run_timed_trials<UInt>(csv, "scaling", "std_stable_sort", key_type, Distribution::Uniform, n, 1, 0, warmups, reps,
                               [](auto& v) { std::stable_sort(v.begin(), v.end()); });
        run_timed_trials<UInt>(csv, "scaling", "block_quicksort", key_type, Distribution::Uniform, n, 1, 128, warmups, reps,
                               [](auto& v) { block_quicksort<128, true>(v.begin(), v.end()); });
        run_timed_trials<UInt>(csv, "scaling", "dual_pivot_quicksort", key_type, Distribution::Uniform, n, 1, 24, warmups, reps,
                               [](auto& v) { dual_pivot_quicksort(v.begin(), v.end()); });
        run_timed_trials<UInt>(csv, "scaling", "radix_sort_lsd", key_type, Distribution::Uniform, n, 1, 8, warmups, reps,
                               [](auto& v) { radix_sort_lsd(v.data(), v.size()); });
    }
}

template <typename UInt>
void run_distributions_for_type(std::ofstream& csv, const std::string& key_type, std::size_t n) {
    const std::vector<Distribution> dists = {
        Distribution::Uniform,
        Distribution::NearlySorted,
        Distribution::ReverseSorted,
        Distribution::OrganPipe,
        Distribution::FewUnique,
        Distribution::Zipfian,
        Distribution::RealDict
    };

    for (Distribution d : dists) {
        std::cout << "  [distributions] " << key_type << " dist=" << to_string(d) << " n=" << n << std::endl;
        const int reps = 9;
        const int warmups = 2;

        run_timed_trials<UInt>(csv, "distributions", "textbook_quicksort", key_type, d, n, 1, 16, warmups, reps,
                               [](auto& v) { textbook_quicksort(v.begin(), v.end()); });
        run_timed_trials<UInt>(csv, "distributions", "textbook_mergesort", key_type, d, n, 1, 16, warmups, reps,
                               [](auto& v) { textbook_mergesort(v.begin(), v.end()); });
        run_timed_trials<UInt>(csv, "distributions", "std_sort", key_type, d, n, 1, 0, warmups, reps,
                               [](auto& v) { std::sort(v.begin(), v.end()); });
        run_timed_trials<UInt>(csv, "distributions", "std_stable_sort", key_type, d, n, 1, 0, warmups, reps,
                               [](auto& v) { std::stable_sort(v.begin(), v.end()); });
        run_timed_trials<UInt>(csv, "distributions", "block_quicksort", key_type, d, n, 1, 128, warmups, reps,
                               [](auto& v) { block_quicksort<128, true>(v.begin(), v.end()); });
        run_timed_trials<UInt>(csv, "distributions", "dual_pivot_quicksort", key_type, d, n, 1, 24, warmups, reps,
                               [](auto& v) { dual_pivot_quicksort(v.begin(), v.end()); });
        run_timed_trials<UInt>(csv, "distributions", "radix_sort_lsd", key_type, d, n, 1, 8, warmups, reps,
                               [](auto& v) { radix_sort_lsd(v.data(), v.size()); });
    }
}

template <std::size_t B>
void run_block_ablation_point(std::ofstream& csv, std::size_t n) {
    run_timed_trials<std::uint64_t>(csv, "ablation_blocksize", "block_qs_branchless", "uint64",
                                    Distribution::Uniform, n, 1, static_cast<int>(B), 2, 9,
                                    [](auto& v) { block_quicksort<B, true>(v.begin(), v.end()); });
    run_timed_trials<std::uint64_t>(csv, "ablation_blocksize", "block_qs_branching", "uint64",
                                    Distribution::Uniform, n, 1, static_cast<int>(B), 2, 9,
                                    [](auto& v) { block_quicksort<B, false>(v.begin(), v.end()); });
    run_timed_trials<std::uint32_t>(csv, "ablation_blocksize", "block_qs_branchless", "uint32",
                                    Distribution::Uniform, n, 1, static_cast<int>(B), 2, 9,
                                    [](auto& v) { block_quicksort<B, true>(v.begin(), v.end()); });
    run_timed_trials<std::uint32_t>(csv, "ablation_blocksize", "block_qs_branching", "uint32",
                                    Distribution::Uniform, n, 1, static_cast<int>(B), 2, 9,
                                    [](auto& v) { block_quicksort<B, false>(v.begin(), v.end()); });
}

void run_cutoff_ablation(std::ofstream& csv, std::size_t n) {
    for (int cutoff : {1, 8, 16, 24, 32, 48, 64}) {
        std::cout << "  [ablation_cutoff] cutoff=" << cutoff << std::endl;
        run_timed_trials<std::uint64_t>(csv, "ablation_cutoff", "block_quicksort", "uint64",
                                        Distribution::Uniform, n, 1, cutoff, 2, 9,
                                        [cutoff](auto& v) { block_quicksort<128, true>(v.begin(), v.end(), std::less<>{}, cutoff); });
        run_timed_trials<std::uint64_t>(csv, "ablation_cutoff", "dual_pivot_quicksort", "uint64",
                                        Distribution::Uniform, n, 1, cutoff, 2, 9,
                                        [cutoff](auto& v) { dual_pivot_quicksort(v.begin(), v.end(), std::less<>{}, cutoff); });
        run_timed_trials<std::uint64_t>(csv, "ablation_cutoff", "textbook_quicksort", "uint64",
                                        Distribution::Uniform, n, 1, cutoff, 2, 9,
                                        [cutoff](auto& v) { textbook_quicksort(v.begin(), v.end(), std::less<>{}, cutoff); });
    }
}

void run_parallel_scaling(std::ofstream& csv) {
    for (std::size_t n : {std::size_t(524288), std::size_t(1048576), std::size_t(4194304), std::size_t(8388608)}) {
        for (Distribution d : {Distribution::Uniform, Distribution::Zipfian}) {
            for (int t : {1, 2, 4}) {
                std::cout << "  [parallel] n=" << n << " dist=" << to_string(d) << " threads=" << t << std::endl;
                run_timed_trials<std::uint64_t>(csv, "parallel", "parallel_block_quicksort", "uint64", d, n, t, 128, 1, 7,
                                                [t](auto& v) { parallel_block_quicksort<128>(v.begin(), v.end(), t); });
                run_timed_trials<std::uint64_t>(csv, "parallel", "gnu_parallel_sort", "uint64", d, n, t, 0, 1, 7,
                                                [t](auto& v) {
                                                    omp_set_num_threads(t);
                                                    __gnu_parallel::sort(v.begin(), v.end());
                                                });
            }
        }
    }
}

template <typename UInt>
void run_op_counts_for_type(std::ofstream& csv, const std::string& key_type) {
    const std::vector<std::size_t> sizes = {1024, 8192, 65536, 524288, 1048576};
    const std::vector<Distribution> dists = {
        Distribution::Uniform, Distribution::NearlySorted,
        Distribution::FewUnique, Distribution::Zipfian, Distribution::RealDict
    };

    for (Distribution d : dists) {
        for (std::size_t n : sizes) {
            if (d != Distribution::Uniform && n != 1048576) continue;
            auto raw = generate<UInt>(d, n, 55555ULL + n,
                                      sizeof(UInt) == 8 ? "datasets/dict_u64.bin" : "datasets/dict_u32.bin");

            auto run_one = [&](const std::string& alg, std::size_t aux_bytes, auto&& fn) {
                std::vector<Tracked<UInt>> tv;
                tv.reserve(n);
                for (UInt x : raw) tv.emplace_back(x);
                OpStats stats;
                Tracked<UInt>::stats = &stats;
                fn(tv);
                Tracked<UInt>::stats = nullptr;
                csv << alg << "," << key_type << "," << to_string(d) << "," << n << ","
                    << stats.comparisons << "," << stats.moves << "," << aux_bytes << "\n";
            };

            const std::size_t elem_sz = sizeof(UInt);
            run_one("textbook_quicksort", 0, [](auto& v) { textbook_quicksort(v.begin(), v.end(), TrackedLess{}); });
            run_one("textbook_mergesort", (n / 2 + 1) * elem_sz, [](auto& v) { textbook_mergesort(v.begin(), v.end(), TrackedLess{}); });
            run_one("std_sort", 0, [](auto& v) { std::sort(v.begin(), v.end(), TrackedLess{}); });
            run_one("std_stable_sort", n * elem_sz, [](auto& v) { std::stable_sort(v.begin(), v.end(), TrackedLess{}); });
            run_one("block_quicksort", 512, [](auto& v) { block_quicksort<128, true>(v.begin(), v.end(), TrackedLess{}); });
            run_one("dual_pivot_quicksort", 0, [](auto& v) { dual_pivot_quicksort(v.begin(), v.end(), TrackedLess{}); });
            run_one("radix_sort_lsd", n * elem_sz + sizeof(UInt) * 256 * sizeof(std::size_t),
                    [n](auto& v) { radix_sort_lsd_tracked(v.data(), n); });
        }
    }
}

}  // namespace

int main(int argc, char** argv) {
    std::string mode = (argc > 1) ? argv[1] : "all";
    const std::string header = "experiment,algorithm,key_type,distribution,n,threads,param,rep,seed,time_ms,ns_per_elem\n";

    if (mode == "all" || mode == "scaling") {
        std::ofstream f("results/scaling.csv");
        f << header;
        std::cout << "=== Running Scaling Experiment ===\n";
        run_scaling_for_type<std::uint64_t>(f, "uint64");
        run_scaling_for_type<std::uint32_t>(f, "uint32");
    }

    if (mode == "all" || mode == "distributions") {
        std::ofstream f("results/distributions.csv");
        f << header;
        std::cout << "=== Running Distribution Comparison Experiment ===\n";
        run_distributions_for_type<std::uint64_t>(f, "uint64", 1048576);
        run_distributions_for_type<std::uint32_t>(f, "uint32", 1048576);
    }

    if (mode == "all" || mode == "ablations") {
        {
            std::ofstream f("results/ablation_blocksize.csv");
            f << header;
            std::cout << "=== Running BlockSize & Branchless Ablation ===\n";
            for (std::size_t n : {std::size_t(1048576), std::size_t(4194304)}) {
                run_block_ablation_point<16>(f, n);
                run_block_ablation_point<32>(f, n);
                run_block_ablation_point<64>(f, n);
                run_block_ablation_point<128>(f, n);
                run_block_ablation_point<256>(f, n);
                run_block_ablation_point<512>(f, n);
                run_block_ablation_point<1024>(f, n);
            }
        }
        {
            std::ofstream f("results/ablation_cutoff.csv");
            f << header;
            std::cout << "=== Running Insertion Cutoff Ablation ===\n";
            run_cutoff_ablation(f, 1048576);
        }
    }

    if (mode == "all" || mode == "parallel") {
        std::ofstream f("results/parallel_scaling.csv");
        f << header;
        std::cout << "=== Running Parallel Scaling Experiment ===\n";
        run_parallel_scaling(f);
    }

    if (mode == "all" || mode == "op_counts") {
        std::ofstream f("results/op_counts.csv");
        f << "algorithm,key_type,distribution,n,comparisons,moves,aux_bytes\n";
        std::cout << "=== Running Operation Counts Experiment ===\n";
        run_op_counts_for_type<std::uint64_t>(f, "uint64");
        run_op_counts_for_type<std::uint32_t>(f, "uint32");
    }

    struct rusage ru {};
    getrusage(RUSAGE_SELF, &ru);
    std::cout << "Peak RSS (KiB): " << ru.ru_maxrss << "\n";
    return 0;
}

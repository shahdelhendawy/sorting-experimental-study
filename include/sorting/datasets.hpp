#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <limits>
#include <numeric>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

namespace pika::datasets {

enum class Distribution {
    Uniform,
    NearlySorted,
    ReverseSorted,
    OrganPipe,
    FewUnique,
    Zipfian,
    RealDict
};

inline std::string to_string(Distribution d) {
    switch (d) {
        case Distribution::Uniform: return "uniform";
        case Distribution::NearlySorted: return "nearly_sorted";
        case Distribution::ReverseSorted: return "reverse_sorted";
        case Distribution::OrganPipe: return "organ_pipe";
        case Distribution::FewUnique: return "few_unique";
        case Distribution::Zipfian: return "zipfian";
        case Distribution::RealDict: return "real_dict";
    }
    return "unknown";
}

template <typename UInt>
std::vector<UInt> load_real_dict_keys(const std::string& path, std::size_t n, std::uint64_t seed) {
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        throw std::runtime_error("Failed to open real dataset file: " + path);
    }
    in.seekg(0, std::ios::end);
    const std::size_t file_bytes = static_cast<std::size_t>(in.tellg());
    in.seekg(0, std::ios::beg);

    const std::size_t count = file_bytes / sizeof(UInt);
    if (count == 0) {
        throw std::runtime_error("Empty real dataset file: " + path);
    }
    std::vector<UInt> base(count);
    in.read(reinterpret_cast<char*>(base.data()), static_cast<std::streamsize>(count * sizeof(UInt)));

    std::vector<UInt> out(n);
    if (n <= count) {
        std::copy_n(base.begin(), n, out.begin());
        return out;
    }

    // Tile deterministically with low-bit tie-break variation if n exceeds dictionary cardinality
    std::mt19937_64 rng(seed);
    for (std::size_t i = 0; i < n; ++i) {
        UInt k = base[i % count];
        if (i >= count) {
            k ^= static_cast<UInt>((i / count) & 0xFFu);
        }
        out[i] = k;
    }
    std::shuffle(out.begin(), out.end(), rng);
    return out;
}

template <typename UInt>
std::vector<UInt> generate(Distribution dist, std::size_t n, std::uint64_t seed,
                           const std::string& dict_path = "datasets/dict_u64.bin") {
    std::vector<UInt> v(n);
    std::mt19937_64 rng(seed);

    switch (dist) {
        case Distribution::Uniform: {
            std::uniform_int_distribution<UInt> udist(0, std::numeric_limits<UInt>::max());
            for (std::size_t i = 0; i < n; ++i) v[i] = udist(rng);
            break;
        }
        case Distribution::NearlySorted: {
            for (std::size_t i = 0; i < n; ++i) v[i] = static_cast<UInt>(i);
            const std::size_t swaps = std::max<std::size_t>(1, n / 100);
            std::uniform_int_distribution<std::size_t> idx_dist(0, n > 0 ? n - 1 : 0);
            if (n > 1) {
                for (std::size_t s = 0; s < swaps; ++s) {
                    std::swap(v[idx_dist(rng)], v[idx_dist(rng)]);
                }
            }
            break;
        }
        case Distribution::ReverseSorted: {
            for (std::size_t i = 0; i < n; ++i) v[i] = static_cast<UInt>(n - i);
            break;
        }
        case Distribution::OrganPipe: {
            const std::size_t half = n / 2;
            for (std::size_t i = 0; i < half; ++i) v[i] = static_cast<UInt>(i);
            for (std::size_t i = half; i < n; ++i) v[i] = static_cast<UInt>(n - 1 - i);
            break;
        }
        case Distribution::FewUnique: {
            std::uniform_int_distribution<UInt> udist(0, 15);
            for (std::size_t i = 0; i < n; ++i) v[i] = udist(rng);
            break;
        }
        case Distribution::Zipfian: {
            // Precompute Zipfian CDF over K = 10000 ranks with alpha = 1.2
            constexpr std::size_t K = 10000;
            std::vector<double> cdf(K);
            double sum = 0.0;
            for (std::size_t k = 1; k <= K; ++k) {
                sum += 1.0 / std::pow(static_cast<double>(k), 1.2);
                cdf[k - 1] = sum;
            }
            for (double& x : cdf) x /= sum;
            std::uniform_real_distribution<double> u01(0.0, 1.0);
            for (std::size_t i = 0; i < n; ++i) {
                const double u = u01(rng);
                auto it = std::lower_bound(cdf.begin(), cdf.end(), u);
                v[i] = static_cast<UInt>(it - cdf.begin());
            }
            break;
        }
        case Distribution::RealDict: {
            return load_real_dict_keys<UInt>(dict_path, n, seed);
        }
    }
    return v;
}

}  // namespace pika::datasets

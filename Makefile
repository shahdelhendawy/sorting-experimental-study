CXX := g++
CXXFLAGS := -std=c++20 -O3 -march=native -fopenmp -Wall -Wextra -Wshadow -Iinclude
LDFLAGS := -fopenmp

BUILD_DIR := build

.PHONY: all test bench clean

all: $(BUILD_DIR)/test_correctness $(BUILD_DIR)/benchmark_runner

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(BUILD_DIR)/test_correctness: tests/test_correctness.cpp include/sorting/*.hpp | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@ $(LDFLAGS)

$(BUILD_DIR)/benchmark_runner: benchmarks/benchmark_runner.cpp include/sorting/*.hpp | $(BUILD_DIR)
	$(CXX) $(CXXFLAGS) $< -o $@ $(LDFLAGS)

test: $(BUILD_DIR)/test_correctness
	python3 scripts/prepare_datasets.py
	./$(BUILD_DIR)/test_correctness

clean:
	rm -rf $(BUILD_DIR)

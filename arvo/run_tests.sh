
#!/usr/bin/env bash

set -euo pipefail
export LC_ALL=C

# Select normal or coverage mode.
coverage=OFF
linker_flags=""

case "${1:-}" in
    "") ;;
    --coverage)
        coverage=ON
        linker_flags="--coverage"
        ;;
    *)
        echo "Usage: bash run_tests.sh [--coverage]"
        exit 1
        ;;
esac

cd /src/fluent-bit

# Use a fresh container for each run.
if [[ -f build/CMakeCache.txt ]]; then
    echo "Please run this script in a fresh container."
    exit 1
fi

unset CFLAGS CXXFLAGS

results=/tmp/arvo-results
mkdir -p "$results"

# Configure Fluent Bit.
cmake -S . -B build \
    -DCMAKE_BUILD_TYPE=Debug \
    -DFLB_DEV=OFF \
    -DFLB_TESTS_INTERNAL=ON \
    -DFLB_TESTS_RUNTIME=OFF \
    -DFLB_TESTS_INTERNAL_FUZZ=OFF \
    -DFLB_TESTS_OSSFUZZ=OFF \
    -DFLB_CONFIG_YAML=OFF \
    -DFLB_COVERAGE="$coverage" \
    -DCMAKE_EXE_LINKER_FLAGS="$linker_flags"

# Build the project and its tests.
make -C build -j2

# Reset coverage counters before testing.
if [[ "$coverage" == ON ]]; then
    find build -type f -name '*.gcda' -delete
fi

# Run the internal tests and preserve their exit status.
test_status=0

ctest --test-dir build -L '^internal$' \
    --output-on-failure --timeout 120 \
    2>&1 | tee "$results/unit-test-results.txt" \
    || test_status=$?

echo "CTest exit code: $test_status"

# Generate the optional coverage report.
if [[ "$coverage" == ON ]]; then
    shopt -s nullglob
    notes=(build/src/CMakeFiles/fluent-bit-static.dir/*.c.gcno)

    if [[ ${#notes[@]} -eq 0 ]]; then
        echo "No coverage files found."
        exit 1
    fi

    for note in "${notes[@]}"; do
        source=$(basename "$note" .gcno)

        echo "=== $source ==="

        llvm-cov gcov -b -n \
            -o "${note%.gcno}.o" \
            "src/$source" || exit 1
    done 2>&1 | tee "$results/core-coverage-raw.txt"

    # Count only the corresponding core C source files.
    awk -v expected="${#notes[@]}" '
        BEGIN { q = sprintf("%c", 39) }

        /^=== / {
            source = $2
            selected = 0
        }

        /^File / {
            selected = ($0 == "File " q "/src/fluent-bit/src/" source q)
        }

        selected && /^Lines executed:/ {
            if (seen[source]++) bad = 1
            split($2, a, ":")
            lines += $4
            covered += int((a[2]+0) * $4 / 100 + 0.5)
            files++
        }

        selected && /^Taken at least once:/ {
            split($4, a, ":")
            branches += $6
            taken += int((a[2]+0) * $6 / 100 + 0.5)
        }

        END {
            if (bad || files != expected || !lines || !branches)
                exit 1

            printf "Source files: %d\n", files
            printf "Line coverage: %d/%d (%.2f%%)\n", \
                covered, lines, 100*covered/lines
            printf "Branch coverage: %d/%d (%.2f%%)\n", \
                taken, branches, 100*taken/branches
        }
    ' "$results/core-coverage-raw.txt" \
        | tee "$results/coverage-summary.txt"
fi

echo "Results saved in $results"

exit "$test_status"

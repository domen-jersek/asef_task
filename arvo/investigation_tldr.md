# ARVO – Investigation Summary

## 1. Understanding the environment

I had not worked with ARVO before, so I started by exploring the contents of `n132/arvo:51132-fix`.

Inside the container, I found the Fluent Bit source code, several fuzzing tools, an existing build script and the necessary compilation tools.

The first important step was understanding how ARVO builds the project:

```bash
cat /src/build.sh
```

The script was mainly designed for fuzz testing and also modified parts of the source code. Since my task was to run existing functional unit tests, I decided not to execute it.

Instead, I investigated Fluent Bit's own build system:

```bash
cat tests/internal/CMakeLists.txt

grep -nE 'FLB_TESTS|enable_testing|add_subdirectory\(tests' CMakeLists.txt
```

Together with the developer documentation, this revealed that Fluent Bit separates internal unit tests, runtime plugin tests and fuzz tests.

The internal tests are compiled into individual executables and registered with CTest. This meant that I could use the project's existing testing infrastructure rather than implement my own.

## 2. Getting the tests to run

I noticed that the ARVO environment contained compiler flags intended for fuzz testing. I removed these flags while keeping the existing Clang compiler.

```bash
unset CFLAGS CXXFLAGS
```

My first attempt at configuring the project failed because the YAML development dependencies were missing.

Interestingly, the original ARVO build script also disabled YAML support. I followed the same approach instead of installing additional dependencies.

The resulting configuration was:

```bash
cmake -S . -B build \
  -DCMAKE_BUILD_TYPE=Debug \
  -DFLB_DEV=OFF \
  -DFLB_TESTS_INTERNAL=ON \
  -DFLB_TESTS_RUNTIME=OFF \
  -DFLB_TESTS_INTERNAL_FUZZ=OFF \
  -DFLB_TESTS_OSSFUZZ=OFF \
  -DFLB_CONFIG_YAML=OFF
```

The project compiled successfully:

```bash
make -C build -j2
```

I then discovered and executed the registered internal tests:

```bash
ctest --test-dir build -N -L '^internal$'

ctest --test-dir build -L '^internal$' \
  --output-on-failure --timeout 120
```

Out of 45 registered test executables, 43 passed and two failed.

At this point, the basic testing procedure was working. However, I wanted to understand why the remaining tests failed.

## 3. Investigating the unexpected failures

Both failing executables were related to AWS credentials. All four failing individual test cases expected two credential requests, but their request count assertions failed.

The output also contained repeated warnings about expired credentials.

```bash
date -u

grep -RnE '2025-10-24|2025-11-09' tests/internal
```

I found three fixed expiration dates in the test fixtures. All were in 2025, while the tests were running in December 2026.

After reading the tests, I understood that the expected request count depended on credentials being cached and reused.

My hypothesis was that expired credentials caused additional refresh requests, breaking this assumption.

To test this, I performed a controlled A–B–A experiment:

| Test data | Passed | Failed |
|---|---:|---:|
| Original dates (2025) | 0 | 2 |
| Temporarily updated dates (2027) | 2 | 0 |
| Restored original dates | 0 | 2 |

I changed only the three expiration dates, rebuilt the two affected test executables and repeated the tests. I then restored the original files and repeated the procedure again.

The implementation, assertions, build configuration and system clock were not deliberately changed.

This provided strong evidence that the observed failures were caused by outdated test fixtures.

I kept the original tests unchanged in the final solution. The goal was to report their actual behavior, not to make every test pass.

## 4. Adding code coverage

For the optional coverage task, I searched the existing build configuration:

```bash
grep -inE 'coverage|gcov|profdata|llvm-cov' \
  CMakeLists.txt DEVELOPER_GUIDE.md
```

I found that Fluent Bit already supports coverage through `FLB_COVERAGE`.

I created a separate container and repeated the working build configuration with coverage enabled.

The compilation progressed successfully, but linking two C++ examples failed because of missing LLVM coverage functions.

I inspected the generated linker command:

```bash
cat build/examples/hello_world_cpp/CMakeFiles/hello_world_cpp.dir/link.txt
```

The compiler was generating coverage instrumentation, but the C++ linker command did not contain the corresponding coverage flag.

Adding the following CMake setting resolved the problem:

```bash
-DCMAKE_EXE_LINKER_FLAGS=--coverage
```

After rebuilding and running the tests, I had both `.gcno` files describing the instrumented code and `.gcda` files containing execution counts.

My first attempt to generate a report failed because LLVM expected a different coverage file name. Providing the exact object file resolved this:

```bash
llvm-cov gcov -b \
  -o build/src/CMakeFiles/fluent-bit-static.dir/flb_sds.c.o \
  src/flb_sds.c
```

The resulting report showed 64.36% line coverage for the SDS implementation. One interesting observation was that memory allocation occurred 10,620 times, but its error-handling path was never executed.

This illustrates why passing tests and high code coverage are different things.

I extended this approach to 82 instrumented C source files in the static Fluent Bit library. I included files with zero coverage and calculated overall coverage using the summed covered and total counts, rather than averaging individual percentages.

## 5. Making the solution reproducible

Finally, I combined the working commands into a single Bash script supporting normal testing and optional coverage.

```bash
bash /tmp/run_tests.sh
```

```bash
bash /tmp/run_tests.sh --coverage
```

I verified both modes independently in fresh containers created from the original ARVO image.

| Metric | Normal mode | Coverage mode |
|---|---:|---:|
| Test executables | 45 | 45 |
| Passed | 43 | 43 |
| Failed | 2 | 2 |
| Test execution time | 44.17 s | 46.52 s |
| Line coverage | — | 42.10% |
| Branch coverage | — | 31.76% |

Coverage is limited to the selected 82 C source files directly inside `src/`. It does not represent the entire project. YAML-related tests, runtime plugin tests and fuzz tests are outside the testing scope.

The final solution requires no additional dependency installation, does not patch the original tests and preserves the actual test exit status.

The complete investigation, raw results and diagnostic experiment are available alongside the script. Usage instructions are provided in `README.md`.
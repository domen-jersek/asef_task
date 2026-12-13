# ARVO investigation

## 1. Getting started

The goal of this task is to find a way to run the existing unit tests of a project inside an ARVO Docker image.

Since I have not worked with ARVO before, I decided to first explore the environment and understand how everything is set up before trying to build or test anything.

There were three available images. I decided to start with the first one and see whether it was suitable for the task before downloading the others.

```bash
docker pull n132/arvo:51132-fix
docker images
```

The image was successfully downloaded and takes up approximately 7.29 GB of disk space.

The image digest is:

`sha256:11c16469edd6dc7fb37b53e87f7847800a8fad3fbf061cd01b83ab23122b60a8`

I then started an interactive container:

```bash
docker run --rm -it --network none --cap-drop ALL --security-opt no-new-privileges --entrypoint /bin/bash n132/arvo:51132-fix
```

I disabled network access and restricted the container's privileges because, at this point, I only needed to explore the files already available inside the image. I also used `--rm` so that the container would be removed when I exited it.

## 2. Exploring the environment

Once inside the container, I wanted to understand where I was, which operating system was running and where the source code was located.

```bash
pwd
ls -lah
ls /
cat /etc/os-release
ls -lah /src
```

I found that the container runs Ubuntu 20.04.6 LTS and that the default working directory is `/src`.

Inside this directory, I found:

```text
/src/
├── aflplusplus/
├── centipede/
├── fluent-bit/
├── honggfuzz/
├── libfuzzer/
├── build.sh
└── llvmsymbol.diff
```

Most of these directories appear to be related to fuzz testing. The `fluent-bit` directory appears to contain the actual project that I need to test.

Fluent Bit is an open-source tool used for collecting and processing logs.

I moved into the project directory to investigate further.

```bash
cd /src/fluent-bit
ls -lah
```

Some of the files and directories that caught my attention were:

```text
fluent-bit/
├── CMakeLists.txt
├── DEVELOPER_GUIDE.md
├── CONTRIBUTING.md
├── README.md
├── build/
├── cmake/
├── include/
├── lib/
├── plugins/
├── src/
├── tests/
└── .git/
```

The presence of `CMakeLists.txt` suggests that the project uses CMake as its build system. More importantly, there is a separate `tests` directory and documentation for developers.

I then checked whether the necessary development tools were already installed.

```bash
cmake --version
make --version
clang --version
gcc --version
```

The installed versions are:

- CMake 3.21.1
- GNU Make 4.2.1
- Clang 15.0.0
- GCC 9.4.0

At this point, I decided to continue with Fluent Bit. The image already contains the source code, existing tests, developer documentation and the basic tools needed to build the project. I did not see a reason to download the other two images yet.

## 3. Understanding how ARVO builds Fluent Bit

Before trying to build the project myself, I wanted to understand how it was originally built for ARVO.

I noticed the `build.sh` script in `/src` and inspected its contents.

```bash
cat /src/build.sh
```

The script modifies part of the source code, sets compiler flags, disables several plugins and finally uses CMake and Make to build the project.

The most interesting part for my task was the following set of CMake options:

```bash
-DFLB_TESTS_INTERNAL=ON
-DFLB_TESTS_INTERNAL_FUZZ=ON
-DFLB_TESTS_OSSFUZZ=ON
```

This was my first indication that Fluent Bit separates ordinary internal tests from fuzz tests.

Since ARVO is designed for vulnerability reproduction, its build configuration is focused on fuzz testing. However, my task is to check whether the project works functionally by running its existing unit tests.

I therefore decided not to execute the original build script yet. Instead, I wanted to find out which parts of its configuration are actually needed for normal unit testing.

I would also prefer not to modify the original source code unless it becomes necessary.

## 4. Finding and understanding the tests

To find out how the tests are organized, I ran:

```bash
ls -lah tests
find tests -maxdepth 2 -name CMakeLists.txt
```

I found the following structure:

```text
tests/
├── internal/
│   └── CMakeLists.txt
├── runtime/
│   └── CMakeLists.txt
├── runtime_shell/
│   └── CMakeLists.txt
└── lib/
```

I initially expected there to be a main CMake configuration inside the `tests` directory.

```bash
cat tests/CMakeLists.txt
```

However, this file does not exist. Each main test category has its own configuration instead.

I then inspected the internal and runtime test configurations individually.

```bash
cat tests/internal/CMakeLists.txt
cat tests/runtime/CMakeLists.txt
```

The internal configuration contains a list of existing unit test source files, including:

```text
hash.c
csv.c
base64.c
utils.c
hashtable.c
parser.c
network.c
```

Some tests are always included, while others depend on which features are enabled during the build.

Further down the configuration, I found a function responsible for preparing the unit tests:

```cmake
prepare_unit_tests(flb-it- "${UNIT_TESTS_FILES}")
```

The function goes through the list of test source files, creates an executable for each of them, links it with the Fluent Bit library and registers it using CMake's `add_test()` function.

For example, `hash.c` should produce a test executable called `flb-it-hash`.

The internal tests are also given the label `internal`, which should make it possible to select this category when running CTest.

The runtime tests follow a similar approach but use the `flb-rt-` prefix. They mainly test the behavior of different components and plugins while the program is running.

Based on this, I decided to focus on the internal tests first, as these are the tests explicitly identified as unit tests in the project's build configuration.

One thing to keep in mind is that each test executable may contain multiple individual test cases. The number of executables is therefore not necessarily the total number of individual unit tests.

## 5. Finding the correct build configuration

The main `CMakeLists.txt` is quite large, so instead of reading the entire file, I searched for the parts related to testing.

```bash
grep -nE 'FLB_TESTS|enable_testing|add_subdirectory\(tests' CMakeLists.txt
```

This revealed four relevant configuration options:

```cmake
option(FLB_TESTS_RUNTIME       "Enable runtime tests"       No)
option(FLB_TESTS_INTERNAL      "Enable internal tests"      No)
option(FLB_TESTS_INTERNAL_FUZZ "Enable internal fuzz tests" No)
option(FLB_TESTS_OSSFUZZ       "Enable OSS-Fuzz build"      No)
```

I also found that enabling `FLB_TESTS_INTERNAL` enables CMake's testing infrastructure and includes the configuration from `tests/internal/`.

```cmake
if(FLB_TESTS_INTERNAL)
  enable_testing()
  add_subdirectory(tests/internal/)
endif()
```

Inside the internal test configuration, the fuzz tests are included separately and only when `FLB_TESTS_INTERNAL_FUZZ` is enabled.

This confirms that it is possible to enable ordinary internal unit tests without enabling the internal fuzz tests.

My current idea is therefore to use a separate CMake build configuration with internal tests enabled and fuzz testing disabled.

However, I still need to check whether the default build configuration works inside the ARVO environment and whether any additional settings are necessary.

## 6. Checking the developer documentation

Before creating my own build command, I wanted to check whether the Fluent Bit developers had already documented how to run the tests.

```bash
grep -inE 'unit test|ctest|FLB_TESTS|make test' DEVELOPER_GUIDE.md CONTRIBUTING.md
```

In `DEVELOPER_GUIDE.md`, I found the following command:

```bash
cmake -DFLB_DEV=On -DFLB_TESTS_RUNTIME=On -DFLB_TESTS_INTERNAL=On ../
```

The documentation also explains that the tests can be run using:

```bash
make test
```

Alternatively, individual test executables can be run directly from the `build/bin` directory.

This was useful because it confirmed that I do not need to implement my own test runner. Fluent Bit already has an established testing infrastructure.

I now understand the basic process:

1. Configure the project with CMake and enable the required tests.
2. Compile the project and its test executables.
3. Execute the tests using the existing testing infrastructure.

Before using the command from the developer guide, I still want to understand what the `FLB_DEV` option does and whether it is necessary for my task.

## 7. Identifying the exact source version

For reproducibility, I also wanted to identify the exact version of Fluent Bit contained in the image.

Since the project contains a `.git` directory, I used:

```bash
git rev-parse HEAD
git log -1 --oneline
git status --short
```

The current commit is:

`e2c524ba7bf0487ba3df569cce8855cb753f084a`

Git did not report any modified or untracked files.

This is particularly useful because I previously noticed that the original ARVO build script modifies some source code before building the project.

The working tree currently appears clean, so I can start from the source version provided in the image without introducing any additional source changes.

## 8. Preparing a normal unit test build

Before trying to configure the project, I wanted to check whether there was already an existing build and whether ARVO had set any special compiler options.

```bash
ls -lah build
```

The build directory only contained an `.empty` file. This means I can start with a fresh CMake configuration.

I then checked the compiler environment variables.

```bash
printenv | grep -E '^(CC|CXX|CFLAGS|CXXFLAGS|LDFLAGS)='
```

The environment was configured to use Clang and Clang++.

```text
CC=clang
CXX=clang++
CFLAGS=-O1 -fno-omit-frame-pointer -gline-tables-only -DFUZZING_BUILD_MODE_UNSAFE_FOR_PRODUCTION
CXXFLAGS=-O1 -fno-omit-frame-pointer -gline-tables-only -DFUZZING_BUILD_MODE_UNSAFE_FOR_PRODUCTION -stdlib=libc++
```

What caught my attention was the `FUZZING_BUILD_MODE_UNSAFE_FOR_PRODUCTION` macro. Since I want to run ordinary functional tests rather than fuzz tests, I decided to remove the inherited compiler flags for my first build attempt while keeping the existing compilers.

I also wanted to understand the `FLB_DEV` option mentioned in the developer guide.

```bash
sed -n '290,350p' CMakeLists.txt
sed -n '540,580p' DEVELOPER_GUIDE.md
```

I found that `FLB_DEV` enables several development features, including debugging, tracing, metrics and internal tests.

The developer guide also explicitly explains that internal tests are used for Fluent Bit's internal libraries, while runtime tests are used for plugins.

This confirmed my decision to focus on internal tests first.

Since internal tests can be enabled directly through `FLB_TESTS_INTERNAL`, I decided not to enable the entire development mode.

My first attempt will use the existing Clang compiler, ordinary compiler settings and the internal unit tests enabled. I will keep the other project features at their default settings where possible and only make further changes if I encounter build problems.

## 9. First configuration attempt

After inspecting the compiler environment, I removed the inherited compiler flags using:

```bash
unset CFLAGS CXXFLAGS
```

I then attempted to configure Fluent Bit with its internal unit tests enabled and fuzz testing disabled.

```bash
cmake -S . -B build \
  -DCMAKE_BUILD_TYPE=Debug \
  -DFLB_DEV=OFF \
  -DFLB_TESTS_INTERNAL=ON \
  -DFLB_TESTS_RUNTIME=OFF \
  -DFLB_TESTS_INTERNAL_FUZZ=OFF \
  -DFLB_TESTS_OSSFUZZ=OFF
```

CMake successfully detected the compilers and several available libraries. However, the configuration eventually failed with the following error:

```text
YAML development dependencies required for YAML
configuration format handling.
```

The error suggested either installing the missing dependencies or disabling YAML configuration support.

This reminded me that the original ARVO build script also contains the following option:

```bash
-DFLB_CONFIG_YAML=OFF
```

Since I want to make use of the existing Docker environment without installing unnecessary dependencies, I decided to try disabling YAML support first.

The downside is that YAML-related unit tests will not be included in this configuration. I will need to account for this when reporting the final test results.

For the next attempt, I will keep the previous configuration unchanged and only add `-DFLB_CONFIG_YAML=OFF`. This should help me identify which configuration changes are actually necessary.

## 10. Second configuration attempt

After finding out that the YAML development dependencies were missing, I repeated the previous CMake command with YAML support disabled.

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

This time, the configuration was successful.

```text
-- Configuring done
-- Generating done
-- Build files have been written to: /src/fluent-bit/build
```

CMake still reported some missing dependencies, including PkgConfig, Journald and PostgreSQL. However, these did not prevent the configuration from completing, so I decided not to make any further changes at this point.

So far, the only additional project feature I explicitly had to disable was YAML configuration support.

I now have a successfully configured build with internal unit tests enabled and fuzz testing disabled, without installing any additional dependencies or manually modifying the source code.

The next step is to compile the project and its test executables.


## 11. Compiling the project

After successfully configuring the project, I wanted to check what CMake had generated.

```bash
ls -lah build
```

The previously empty build directory now contained a Makefile, CMakeCache.txt, CTestTestfile.cmake and several other generated files and directories.

I also checked whether the intended test configuration was correctly stored in the CMake cache.

```bash
grep -E '^FLB_(TESTS|CONFIG_YAML|DEV)' build/CMakeCache.txt
```

The output confirmed the following settings:

```text
FLB_CONFIG_YAML:BOOL=OFF
FLB_DEV:UNINITIALIZED=OFF
FLB_TESTS_INTERNAL:BOOL=ON
FLB_TESTS_INTERNAL_FUZZ:BOOL=OFF
FLB_TESTS_OSSFUZZ:BOOL=OFF
FLB_TESTS_RUNTIME:BOOL=OFF
```

Before starting the build, I checked the available processing units inside the container.

```bash
nproc
```

The output was 4. I decided to use two parallel build jobs to avoid putting too much load on my computer.

```bash
make -C build -j2
```

During compilation, I noticed that Fluent Bit builds several bundled libraries before compiling its own components and test executables.

There were also some compiler warnings and warnings about missing Automake and Autoconf tools. However, the compilation continued without these warnings becoming fatal errors.

The build eventually reached 100% and completed successfully.

This means that I managed to compile Fluent Bit and its internal test executables using the dependencies already available inside the ARVO image. No additional dependencies or manual source code modifications were needed.

The next step is to identify the available test executables, run an individual test manually to understand its output and then execute the complete enabled internal test suite using CTest.

## 12. Running the unit tests

Now that the project had been successfully compiled, I wanted to check which internal test executables had been generated.

```bash
ls build/bin | grep '^flb-it-'
```

I then used CTest to list the registered internal tests without executing them.

```bash
ctest --test-dir build -N -L '^internal$'
```

CTest reported a total of 45 registered tests.

Before running the entire suite, I wanted to see how an individual test executable works. I used the SDS test mentioned in the developer guide.

```bash
cd build
./bin/flb-it-sds
cd ..
```

The executable ran three individual test cases:

- sds_usage
- sds_printf
- sds_cat_utf8

All three passed.

This also confirmed that a single CTest entry can contain multiple individual unit test cases.

I then ran the entire enabled internal test suite.

```bash
set -o pipefail
ctest --test-dir build -L '^internal$' --output-on-failure --timeout 120 2>&1 | tee unit-test-results.txt
```

I used `tee` to display the results in the terminal while also saving them to a file.

The results were:

- Total registered tests: 45
- Passed: 43
- Failed: 2
- Success rate: 95.56%
- Total execution time: 45.02 seconds

The two failed test executables were:

- flb-it-aws_credentials_sts
- flb-it-aws_credentials_http

The first executable reported 3 failed test cases out of 10, while the second reported 1 failed test case out of 3.

## 13. Investigating the failed tests

While reading the output of the failed tests, I noticed repeated warnings about credential expiration dates.

The dates mentioned in the warnings were October 24, 2025 and November 9, 2025.

Since I am running these tests in December 2026, both dates are already in the past.

All four failed test cases also failed the same type of assertion:

```c
g_request_count == 2
```

My current hypothesis is that the tests use fixed expiration dates that were valid when the tests were originally written. Since these dates have now passed, the credential provider may be performing additional refresh requests, which would explain why the expected request count is no longer correct.

I want to investigate this further before concluding that these failures are caused by outdated test data rather than a functional issue in Fluent Bit.

The original test results will be preserved regardless of the outcome of this investigation.


## 14. Checking whether the failures are time-dependent

To investigate my hypothesis about expired credentials, I first checked the current time inside the container.

```bash
date -u
```

The output confirmed that the container was using December 10, 2026.

I then searched the internal test files for the expiration dates mentioned in the warnings.

```bash
grep -RnE '2025-10-24|2025-11-09' tests/internal
```

I found three hardcoded expiration dates in two test files:

- `tests/internal/aws_credentials_http.c`, line 21
- `tests/internal/aws_credentials_sts.c`, lines 48 and 70

All three dates were in 2025, meaning that the credentials represented by these test responses had already expired.

Before changing anything, I wanted to check whether the failures were reproducible.

```bash
ctest --test-dir build --rerun-failed \
  --output-on-failure --timeout 120 \
  2>&1 | tee failed-tests-rerun.txt
```

Both test executables failed again, with the same four failed individual test cases and the same credential expiration warnings.

This supports my initial hypothesis that the failures are related to the current date rather than the build configuration.

My next idea is to perform a small controlled experiment. I will temporarily move the expiration dates in the simulated test responses into the future while keeping the implementation, assertions, build configuration and system time unchanged.

If the previously failing tests pass after this change, it would provide strong evidence that the original failures are caused by outdated test data.

I will keep the original test results separate from the experiment and restore the original test files afterwards.


## 15. Testing the expiration date hypothesis

Before changing the test data, I wanted to understand what the failing assertions were actually checking.

```bash
sed -n '220,255p' tests/internal/aws_credentials_http.c
sed -n '445,485p' tests/internal/aws_credentials_sts.c
```

I found a comment explaining why the expected request count is 2. The first call should retrieve the credentials, the second should use the cached credentials, and the explicit refresh should make another request.

This made the expiration date hypothesis even more plausible. If the credentials are already expired, the second call may need to retrieve them again instead of using the cache.

I first checked that the two test files had not been modified.

```bash
git diff -- tests/internal/aws_credentials_http.c \
  tests/internal/aws_credentials_sts.c
```

I then temporarily changed the three expiration dates from 2025 to 2027.

```bash
sed -i \
  -e 's/2025-10-24T23:00:23Z/2027-10-24T23:00:23Z/g' \
  -e 's/2025-11-09T13:34:41Z/2027-11-09T13:34:41Z/g' \
  tests/internal/aws_credentials_http.c \
  tests/internal/aws_credentials_sts.c
```

I inspected the changes again using Git and confirmed that only the three expiration dates had been modified.

Instead of rebuilding the entire project, I rebuilt only the two affected test executables.

```bash
make -C build -j2 \
  flb-it-aws_credentials_sts \
  flb-it-aws_credentials_http
```

I then executed both tests again.

```bash
ctest --test-dir build \
  -R '^flb-it-aws_credentials_(sts|http)$' \
  --output-on-failure --timeout 120 \
  2>&1 | tee expiration-experiment.txt
```

This time, both test executables passed.

```text
100% tests passed, 0 tests failed out of 2
Total Test time (real) = 0.06 sec
```

This provides strong evidence that the original failures were caused by outdated expiration dates in the test data.

I did not change the Fluent Bit implementation, the test assertions, the build configuration or the system time.

The change was only made for diagnostic purposes. Moving the dates to 2027 is not a permanent solution, since these dates will eventually expire as well.

I will now restore the original test files and repeat the experiment to see whether the failures return. The results from the unmodified tests will remain the primary results of this investigation.

## 16. Restoring the original tests

Although both tests passed after changing the expiration dates, I wanted to check whether the failures would return if I restored the original test data.

First, I saved the changes as a patch so that the experiment could be reproduced later.

```bash
git --no-pager diff -- \
  tests/internal/aws_credentials_http.c \
  tests/internal/aws_credentials_sts.c \
  > expiration-experiment.patch
```

I then restored the original test files.

```bash
git restore -- \
  tests/internal/aws_credentials_http.c \
  tests/internal/aws_credentials_sts.c
```

To make sure the changes had been reverted, I checked the differences again.

```bash
git --no-pager diff -- \
  tests/internal/aws_credentials_http.c \
  tests/internal/aws_credentials_sts.c
```

The output was empty, confirming that the two test files had been restored.

I rebuilt the affected executables and ran them again.

```bash
make -C build -j2 \
  flb-it-aws_credentials_sts \
  flb-it-aws_credentials_http

ctest --test-dir build \
  -R '^flb-it-aws_credentials_(sts|http)$' \
  --output-on-failure --timeout 120 \
  2>&1 | tee expiration-restored.txt
```

As expected, both test executables failed again with the same four failed individual test cases.

The results of the experiment were:

| Experiment | Passed | Failed |
|---|---:|---:|
| Original expiration dates | 0 | 2 |
| Updated expiration dates | 2 | 0 |
| Restored expiration dates | 0 | 2 |

This provides strong evidence that the failures are caused by expired test data rather than the build configuration.

I decided to keep the original tests unchanged in my final solution. The purpose of the task is to execute the existing tests and report their actual results, not to make every test pass.

The primary result therefore remains 43 passed and 2 failed test executables out of 45 registered internal tests.

The expiration date experiment explains the observed failures and is reported separately.


## 17. Exploring code coverage

After completing the unit test investigation, I decided to explore code coverage, which is an optional part of the task.

Since the project was compiled using Clang, I first checked whether LLVM coverage tools were already available inside the container.

```bash
which llvm-cov
which llvm-profdata
llvm-cov --version
llvm-profdata --version
```

Both tools were available in `/usr/local/bin`. The LLVM coverage tool reported version 15.0.0git. The version argument was not supported by llvm-profdata.

Before introducing any new compiler settings, I wanted to check whether Fluent Bit already provides its own coverage configuration.

```bash
grep -inE 'coverage|gcov|profdata|llvm-cov' \
  CMakeLists.txt DEVELOPER_GUIDE.md

grep -RinE 'coverage|gcov|profdata|llvm-cov' cmake/
```

I found an existing CMake option:

```cmake
option(FLB_COVERAGE "Build with code-coverage" No)
```

Enabling this option adds the following compiler flags:

```bash
-g -O0 --coverage -fprofile-arcs -ftest-coverage
```

This indicates that Fluent Bit already supports gcov-style code coverage.

Instead of introducing a completely different coverage configuration, I decided to investigate the existing support first.

I also want to keep the original functional build and its results separate from the coverage experiment, so that the optional coverage task does not interfere with the already working solution.


## 18. Preparing a separate coverage build

Before enabling coverage, I wanted to check exactly what the existing CMake option does.

```bash
sed -n '375,395p' CMakeLists.txt
```

I found that enabling `FLB_COVERAGE` adds coverage-related compiler flags and sets the build type to Debug.

I also checked which other coverage tools were installed.

```bash
command -v gcov
command -v gcovr
command -v lcov
command -v genhtml
```

Only gcov was available in addition to the LLVM tools I had already found.

After reading about LLVM's coverage tools, I understood that the flags used by Fluent Bit produce gcov-style coverage data. Since I am using Clang, I decided to try `llvm-cov gcov` to process this data.

I also copied the original test results and the expiration date experiment files from the container to my local machine using `docker cp`.

Rather than modifying my existing working build, I decided to use a second container created from the same ARVO image. This allows me to investigate coverage independently while preserving the original environment and results.

My plan is to repeat the working build configuration with only one additional option:

```bash
-DFLB_COVERAGE=ON
```

I will then check whether the expected coverage data files are generated during compilation and test execution.

## 19. First coverage build attempt

I started a new container using the same ARVO image so that I could keep my original functional build separate from the coverage experiment.

```bash
docker run --rm -it --name arvo-coverage \
  --network none --cap-drop ALL \
  --security-opt no-new-privileges \
  --entrypoint /bin/bash n132/arvo:51132-fix
```

Inside the container, I repeated the previously working configuration with coverage enabled.

```bash
cd /src/fluent-bit
unset CFLAGS CXXFLAGS

cmake -S . -B build \
  -DCMAKE_BUILD_TYPE=Debug \
  -DFLB_DEV=OFF \
  -DFLB_TESTS_INTERNAL=ON \
  -DFLB_TESTS_RUNTIME=OFF \
  -DFLB_TESTS_INTERNAL_FUZZ=OFF \
  -DFLB_TESTS_OSSFUZZ=OFF \
  -DFLB_CONFIG_YAML=OFF \
  -DFLB_COVERAGE=ON
```

The configuration completed successfully, so I started the build.

```bash
make -C build -j2
```

The build reached 100%, but unlike the original build, it did not complete successfully.

The error occurred while linking two C++ example programs. The linker reported several undefined references to LLVM coverage functions.

I still wanted to check whether the coverage-related files had been generated.

```bash
find build -name '*.gcno' | head -10
find build -name '*.gcno' | wc -l
```

I found a total of 815 `.gcno` files. This shows that coverage instrumentation was applied during compilation, even though the complete build failed.

Looking back at the CMake configuration, I noticed that the FLB_COVERAGE option adds coverage flags to CMAKE_C_FLAGS, but does not explicitly configure coverage for C++ linking.

My current hypothesis is that the C++ example programs contain instrumented C code, but the linker is not including the required LLVM coverage runtime.

Rather than disabling additional project components, I want to first check the generated linker command and see whether adding the appropriate linker flag resolves the problem.

## 20. Resolving the coverage linking error

After the first coverage build failed, I wanted to check whether the linker was actually missing the coverage flags.

I inspected the linker command generated by CMake for one of the failing C++ examples.

```bash
cat build/examples/hello_world_cpp/CMakeFiles/hello_world_cpp.dir/link.txt
```

The command was using clang++, but it did not include the `--coverage` flag.

I also checked the linker configuration stored in the CMake cache.

```bash
grep '^CMAKE_EXE_LINKER_FLAGS:' build/CMakeCache.txt
```

The output was:

```text
CMAKE_EXE_LINKER_FLAGS:STRING=
```

This supported my hypothesis that the instrumented C code was being linked without the required coverage runtime.

I decided to add the missing linker flag without changing the source code or disabling any additional components.

```bash
cmake -S . -B build \
  -DCMAKE_EXE_LINKER_FLAGS=--coverage
```

I then repeated the build.

```bash
make -C build -j2
```

This time, the build completed successfully, including both C++ examples that had previously failed.

I now have a working coverage-enabled build in a separate container.

The next step is to remove any coverage execution data generated during the build itself, run the original internal tests and inspect the resulting coverage data.

## 21. Running the tests with coverage enabled

Now that the coverage build was working, I wanted to check whether running the tests would actually generate coverage data.

Before running the tests, I checked for existing execution data.

```bash
find build -type f -name '*.gcda' | wc -l
```

The result was 0, so no coverage execution data was present in the build directory.

I then ran the same internal test suite as before.

```bash
set -o pipefail

ctest --test-dir build -L '^internal$' \
  --output-on-failure --timeout 120 \
  2>&1 | tee coverage-test-results.txt

echo "CTest exit code: $?"
```

The results were consistent with the original build. Out of 45 test executables, 43 passed and the same two AWS credential test executables failed.

I ran the test suite twice and obtained the same pass/fail results. The second execution took 46.48 seconds.

CTest returned exit code 8 because of the failed tests.

I then checked whether coverage execution files had been generated.

```bash
find build -name '*.gcda' | wc -l
```

The result was 575 files.

To understand how the coverage data is organized, I searched for files related to the SDS implementation.

```bash
find build -name 'flb_sds.c.gc*'
```

I found coverage metadata for both the static and shared Fluent Bit libraries, but execution data was present only for the static library.

This is consistent with the internal tests being linked against the static library.

Since I executed the test suite twice, the collected execution counts may contain data from both runs. Before producing the final coverage report, I will reset the counters and execute the test suite once.

My next step is to generate a coverage report for a single source file using llvm-cov gcov. Once I understand its output, I can extend the same approach to more source files.


## 22. First attempt at generating a coverage report

Since I had previously run the tests twice, I removed the existing coverage execution data and ran the test suite once again.

```bash
find build -type f -name '*.gcda' -delete

ctest --test-dir build -L '^internal$' \
  --output-on-failure --timeout 120 \
  2>&1 | tee coverage-clean-run.txt
```

The results were again consistent with the original build. Out of 45 test executables, 43 passed and the same two failed. The execution took 46.43 seconds.

I then tried to generate a coverage report for the SDS implementation.

```bash
llvm-cov gcov -b \
  -o build/src/CMakeFiles/fluent-bit-static.dir \
  src/flb_sds.c
```

However, llvm-cov could not find the expected coverage file.

```text
flb_sds.gcno: No such file or directory
```

Looking at the files I had previously found, I noticed that the actual file was called `flb_sds.c.gcno`, rather than `flb_sds.gcno`.

After checking the LLVM documentation, I found that the object file can be specified directly instead of providing only its directory.

My next step is to try this approach using the coverage data that has already been collected.


## 23. Successfully generating the first coverage report

After identifying the problem with the coverage file name, I repeated the command using the exact object file path.

```bash
llvm-cov gcov -b \
  -o build/src/CMakeFiles/fluent-bit-static.dir/flb_sds.c.o \
  src/flb_sds.c
```

This time, the command worked and generated several `.gcov` files.

The results for `flb_sds.c` were:

- Lines executed: 64.36% of 289
- Branches executed: 71.54% of 123
- Branches taken at least once: 49.59% of 123

I then inspected the generated report.

```bash
ls *.gcov
head -60 flb_sds.c.gcov
```

The report contained the original source code together with execution counts for individual lines.

For example, the memory allocation inside the `sds_alloc` function was executed 10,620 times, but the lines responsible for handling allocation failure were never executed.

This helped me understand the difference between passing tests and code coverage. Even when tests pass, some parts of the implementation may remain untested.

Now that I have successfully generated a coverage report for one source file, I want to extend the same method to the main C source files compiled into the static Fluent Bit library.

I will initially exclude third-party libraries, test code, plugins and duplicate shared-library builds to keep the scope of the coverage measurement clear.

## 24. Measuring coverage across the core source files

After successfully generating a coverage report for a single source file, I wanted to get a broader idea of how much of the Fluent Bit implementation was exercised by the internal tests.

I first counted the instrumented C source files in the static library build directory.

```bash
find build/src/CMakeFiles/fluent-bit-static.dir \
  -maxdepth 1 -name '*.c.gcno' | wc -l
```

I found 82 files.

I then used a simple loop to generate coverage statistics for each of them.

```bash
for note in build/src/CMakeFiles/fluent-bit-static.dir/*.c.gcno; do
    source=$(basename "$note" .gcno)

    echo "=== $source ==="

    llvm-cov gcov -b -n \
        -o "${note%.gcno}.o" \
        "src/$source"
done 2>&1 | tee core-coverage-raw.txt
```

Since llvm-cov also reports coverage for included header files, I only considered the corresponding C source file from each report when calculating the overall coverage.

The resulting coverage was:

| Metric | Covered | Total | Coverage |
|---|---:|---:|---:|
| Lines | 8643 | 20548 | 42.06% |
| Branches taken | 3222 | 10158 | 31.72% |

I reconstructed the covered counts from the reported percentages and totals and calculated the overall percentages using the summed counts.

Files with zero coverage were also included.

These results describe the selected core C source files rather than the entire Fluent Bit project. Header files, plugins, third-party libraries and other build targets are outside the scope of this measurement.

Since coverage was an optional part of the task, I decided that this measurement was sufficient and did not extend the experiment further.

## 25. Automating and verifying the final approach

After completing the manual investigation, I wanted to make the entire procedure easier to reproduce.

I combined the commands that had worked during my experiments into a single Bash script called `run_tests.sh`.

The script supports two modes:

- Running the internal unit tests.
- Running the internal unit tests with coverage enabled.

It configures the project, builds it, runs the tests and saves the results. In coverage mode, it also collects and summarizes the coverage data for the selected core C source files.

To make sure the script did not depend on anything I had done during the manual investigation, I tested both modes in separate fresh containers created from the original ARVO image.

```bash
bash /tmp/run_tests.sh
```

```bash
bash /tmp/run_tests.sh --coverage
```

Both runs successfully completed the build and executed all 45 registered internal test programs.

The results were consistent with my previous experiments.

| Metric | Normal mode | Coverage mode |
|---|---:|---:|
| Test programs | 45 | 45 |
| Passed | 43 | 43 |
| Failed | 2 | 2 |
| Execution time | 44.17 s | 46.52 s |
| CTest exit code | 8 | 8 |

The coverage mode also produced the following results:

- Source files: 82
- Line coverage: 8650/20548 (42.10%)
- Branch coverage: 3226/10158 (31.76%)

The small differences compared to the manual coverage experiment indicate that slightly different execution paths were observed between the runs.

The same two AWS credential test programs failed in both modes. As established in my earlier experiment, these failures are related to expired dates in the test fixtures.

I decided to leave the original tests unchanged and preserve their actual results.

Both modes can now be reproduced using the original ARVO image without installing additional dependencies or manually modifying the project source code.

This concludes my investigation.
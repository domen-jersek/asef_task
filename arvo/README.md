# ARVO – Fluent Bit Unit Testing

## Overview

The goal of this task was to find a way to run the existing unit tests of a project inside an ARVO Docker image.

I selected `n132/arvo:51132-fix`, which contains the Fluent Bit project. I investigated its build system, configured and executed the internal unit tests, investigated the failed tests and additionally measured code coverage.

I combined the working procedure into a Bash script that supports both normal testing and optional coverage measurement.

## Environment

| Component | Version |
|---|---|
| Docker image | `n132/arvo:51132-fix` |
| Operating system | Ubuntu 20.04.6 LTS |
| Compiler | Clang 15 |
| CMake | 3.21.1 |
| GNU Make | 4.2.1 |

Fluent Bit commit:

`e2c524ba7bf0487ba3df569cce8855cb753f084a`

Image digest:

`sha256:11c16469edd6dc7fb37b53e87f7847800a8fad3fbf061cd01b83ab23122b60a8`

## How to run

Docker is the only external requirement. No additional dependencies need to be installed inside the container.

### 1. Download the image

```bash
docker pull n132/arvo:51132-fix
```

### 2. Start a fresh container

```bash
docker run --rm -it --name arvo-test --network none --cap-drop ALL --security-opt no-new-privileges --entrypoint /bin/bash n132/arvo:51132-fix
```

### 3. Copy the script into the container

From another terminal, in the directory containing this README:

```bash
docker cp ./run_tests.sh arvo-test:/tmp/run_tests.sh
```

### 4. Run the tests

Inside the container:

```bash
bash /tmp/run_tests.sh
```

Alternatively, to run the tests with code coverage enabled:

```bash
bash /tmp/run_tests.sh --coverage
```

Use a fresh container for each run. The two commands are alternative execution modes and should not be executed consecutively in the same container.

The script configures and builds Fluent Bit, executes the internal tests using CTest and saves the results.

### 5. Retrieve the results

The generated files are stored in `/tmp/arvo-results`.

From the host terminal, before exiting the container:

```bash
docker cp arvo-test:/tmp/arvo-results ./run-output
```

Use a new local output directory for each run.

The normal mode produces:

- `unit-test-results.txt`

The coverage mode additionally produces:

- `core-coverage-raw.txt`
- `coverage-summary.txt`

The container can then be closed by running `exit` inside it.

## Results

Both execution modes were verified in separate fresh containers on December 10, 2026.

| Metric | Normal mode | Coverage mode |
|---|---:|---:|
| Test executables | 45 | 45 |
| Passed | 43 | 43 |
| Failed | 2 | 2 |
| Execution time | 44.17 s | 46.52 s |

The two failing test executables were:

- `flb-it-aws_credentials_sts`
- `flb-it-aws_credentials_http`

The failures were investigated and linked to expired dates in the original test fixtures.

I verified this by temporarily changing only the expiration dates to future dates. Both failing test executables then passed. After restoring the original dates, both failed again.

The original tests were preserved in the final solution. The script therefore returns a non-zero CTest status when tests fail. In my verification runs, this status was 8.

## Code coverage

Coverage was measured using the existing Fluent Bit coverage option and `llvm-cov gcov`.

| Metric | Covered | Total | Coverage |
|---|---:|---:|---:|
| Lines | 8650 | 20548 | 42.10% |
| Branches taken | 3226 | 10158 | 31.76% |

The measurement covers 82 instrumented C source files located directly in `src/` and compiled into the static Fluent Bit library.

The percentages are calculated from the summed counts reconstructed from LLVM's per-file reports, including files with zero coverage.

Header files, plugins, third-party libraries and other build targets are excluded. These results therefore do not represent coverage of the entire Fluent Bit project.

The exact coverage percentages may vary slightly between runs.

## Scope and limitations

The script runs the internal unit tests. Runtime plugin tests and fuzz tests are not included.

YAML support is disabled because its development dependencies are missing from the image.

The final script does not patch the source code or modify the original test fixtures.

## Repository contents

- `run_tests.sh` – reproducible testing procedure with optional coverage.
- `investigation.md` – detailed investigation, decisions and experiments.
- `results/` – original test results, diagnostic experiment and script verification.
- `coverage/` – coverage reports and verification results.
- `investigation_tldr.md` – a short summary of the investigation and key findings.

The detailed reasoning behind the build configuration, test failures and coverage methodology is available in `investigation.md`.
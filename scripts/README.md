# scripts/

Scripts that do the repetitive work for us: building curl, running its tests and
checking our model. They are written with AI help and reviewed by the team.

## Ready to use

| Script | What it does |
|---|---|
| [verify_curl_constraints.sh](verify_curl_constraints.sh) | Re-checks every rule, side effect and the LDAP library requirement (R1) in `models/curl.yaml` by running curl's `configure` with combinations that break them (14 checks). Takes a few minutes and saves the results in `results/verification/` |

How to run it, from the repository root (curl must be downloaded into `systems/curl`
first, see [systems/README.md](../systems/README.md)):

```sh
bash scripts/verify_curl_constraints.sh
```

It works on Linux and macOS. On macOS it automatically uses Homebrew's `openssl@3`. The R1
check only works on a machine without LDAP libraries. On a machine that has them (like
our Macs) it is reported as `SKIP`, not as a failure.

To use a curl source tree somewhere else than `systems/curl`, set `CURL_DIR`:

```sh
CURL_DIR=/path/to/curl bash scripts/verify_curl_constraints.sh
```

## run_config.sh (D5)

Builds curl with one configuration, runs its tests and saves the results.

### First-time setup

Run these once, from the repository root:

```sh
# 1. Download curl (see systems/README.md for the packages it needs)
git clone --depth 1 --branch curl-8_17_0 https://github.com/curl/curl.git systems/curl

# 2. Install the YAML reader, inside the repository only
python3 -m venv .venv
.venv/bin/pip install pyyaml

# 3. Install lcov (macOS; on Ubuntu: sudo apt install lcov)
brew install lcov
```

### Running it

```sh
scripts/run_config.sh models/configs/no-ftp.yaml 1 to 100    # tests 1 to 100
scripts/run_config.sh models/configs/no-ftp.yaml             # all tests
```

A configuration file picks values for options (see
[models/schema.md](../models/schema.md#configuration-files)). Examples are in
[models/configs/](../models/configs/). The files there are partial configurations from D5
to D7. From D9 on, new configurations must be full: a value for every option, and no
`auto`.

The script:

1. turns the configuration into `configure` flags, using `models/curl.yaml`,
2. removes the previous build, then runs `configure` and `make`,
3. runs curl's tests (`runtests.pl -a -n`, so a failed test does not stop the run),
4. collects line, function and branch coverage with `lcov`,
5. saves everything in `results/<configuration-name>/`, replacing an earlier run with that
   name. See [results/README.md](../results/README.md).

### Existing tests and new tests on the same build

```sh
scripts/run_config.sh --new-tests tests/generated models/configs/valid-2way/valid2-01.yaml
```

This runs curl's own tests first and then our new tests on the same build. It writes two
folders: `results/<name>/` (existing tests) and `results/<name>-with-new/` (the coverage of
existing and new tests together; its test counts are of the new tests only).

### Many configurations at the same time

```sh
.venv/bin/python scripts/run_many.py <curl-copy> [<curl-copy> ...] -- <config.yaml> ...
```

Each curl copy is a separate clone of curl 8.17.0 in which `autoreconf -fi` was run. On our
Mac, 49 configurations took 56 minutes with 6 copies.

### Searching for silent rules

```sh
.venv/bin/python scripts/scan_constraints.py <curl-copy>
```

The copy must be configured with every option on. For every two options X and Y, the script
compiles curl's library with Y off, once with X on and once with X off. If the two are the
same, X silently needs Y. It takes about half a minute. It cannot see rules that only
`configure` applies, such as "HSTS needs TLS".

### Coverage table (D6)

After running the configurations you want to compare:

```sh
.venv/bin/python scripts/config_tools.py table results
```

This writes [results/coverage_table.md](../results/coverage_table.md) from the
`summary.json` of every run. To compare configurations fairly, run them all with the same
tests. On our Mac the full test suite takes about 3 to 8 minutes per configuration.

### Combined coverage of several runs (D10)

To see how much of curl a whole set of configurations covers together:

```sh
.venv/bin/python scripts/config_tools.py merge combined-covering-array results/ca-*
```

This merges the `coverage/lcov.info` of every run with `lcov --add-tracefile` and writes
`results/<name>/summary.json`. A line, function or branch counts as covered if **any** of
the runs covered it, and the total is all the code compiled in at least one run. The
`table` command then lists it in its own section.

`merge` refuses runs from different machines or curl versions. If one of the runs has no
branch data (made before D10), the combined branch numbers are left out.

| Exit code | Meaning |
|---|---|
| 0 | curl was built and no test failed |
| 1 | The build failed or a test failed. The reason is in the results folder |
| 2 | It could not start, for example a wrong value in the configuration file |

### Good to know

- A combination that breaks a rule is **not** rejected. It goes to `configure` as it is.
  After the build, the script compares what was asked for with what was built. It prints
  `NOT BUILT AS ASKED` and writes the options to `built.different_from_request` in
  `summary.json`. `config_tools.py check-build results/<name> ...` prints the same check
  again for finished runs.
- Two things are added to every build because they depend on the machine, not on the
  configuration: `--without-libpsl`, and on macOS the path of Homebrew's `openssl@3`.
- If XAMPP is installed, its `pkg-config` breaks the build, so the script hides XAMPP from
  its own `PATH`. Nothing outside the script changes.
- Only one build can exist at a time in one curl folder. To run several configurations at
  the same time, use `run_many.py` (below), which gives each of them its own copy of curl.
- Coverage uses `CFLAGS="--coverage -O0 -g"`, not curl's `--enable-code-coverage`. With
  Apple Clang that flag produces LLVM coverage data, which `lcov` cannot read.
- Coverage counts can differ by a few lines between two runs of the same configuration.
- Branch coverage (D10) counts both directions of every `if`/`switch` decision. The script
  turns it on with `--rc branch_coverage=1` on lcov 2.x and `--rc lcov_branch_coverage=1`
  on lcov 1.x. Runs made before D10 have no branch numbers; the table shows `-` for them.
- lcov 2.x stops when a line ran but none of its branches did. With Apple Clang this
  happens for a few branches whose condition spans several lines (4 of about 35,000 in
  our test run), so the script reports them as warnings in `coverage/lcov.log` instead.
- If lcov cannot read the test counts at all, the script prints a `WARNING`. The coverage
  of that run is then not real.

Tested on macOS (Apple Silicon) for D5 and D6, and on Ubuntu 24.04 for the D7 runs
(see [tests/generated/before-after.md](../tests/generated/before-after.md)).

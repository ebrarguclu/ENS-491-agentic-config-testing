# Coverage statistics: default configuration, 2-way and 3-way covering arrays

Made in January 2027 with the covering arrays that respect all 10 rules of the model. The
December numbers are kept at the end of this page.

## How we calculate coverage

Our advisor showed us this method. For a set of configurations:

    coverage = lines that ran in at least one build / lines compiled in at least one build

Example: build 1 compiles lines 1, 2, 3 and runs 1 and 3. Build 2 compiles lines 1, 5, 6, 7
and runs 1 and 5. Together they run lines 1, 3, 5 of 1, 2, 3, 5, 6, 7, so 3 / 6 = 50%.
`scripts/config_tools.py merge` does this for lines, functions and branches.

On every configuration we run the existing tests (T) and then the new tests (T') on the same
build, so the difference comes only from the new tests.

## Results

| Tests | Configurations | Builds | Line coverage | Function coverage | Branch coverage |
|---|---|---|---|---|---|
| T | default | 1 | 37,193 / 55,069 (67.54%) | 2,158 / 2,666 (80.95%) | 19,514 / 41,953 (46.51%) |
| T and T' | default | 1 | 37,193 / 55,069 (67.54%) | 2,158 / 2,666 (80.95%) | 19,514 / 41,953 (46.51%) |
| T | 2-way array | 10 | 37,646 / 56,004 (67.22%) | 2,167 / 2,669 (81.19%) | 21,027 / 43,042 (48.85%) |
| T and T' | 2-way array | 10 | 37,655 / 56,004 (67.24%) | 2,167 / 2,669 (81.19%) | 21,034 / 43,042 (48.87%) |
| T | 3-way array | 30 | 37,684 / 56,061 (67.22%) | 2,164 / 2,671 (81.02%) | 23,392 / 46,017 (50.83%) |
| T and T' | 3-way array | 30 | 37,693 / 56,061 (67.24%) | 2,164 / 2,671 (81.02%) | 23,399 / 46,017 (50.85%) |

## What the numbers show

- **Everything we asked for was built.** In all 41 configurations of the table, no option is
  different from the request. All 916 possible pairs and all 12,012 possible triples are in
  the finished builds.
- **The arrays run more lines than the default**, but their line percentage is a little
  lower, because their builds also compile more code. Branch coverage is clearly higher.
- **The arrays miss some lines that the default runs:** 135 lines in the 2-way array and 115
  in the 3-way array. 108 of them are in `lib/urlapi.c`. Only test 1560 reaches them, and it
  needs 8 of our options on together. So the default should always be run with the arrays.
- **The new 3-way array runs 90 lines fewer than the December one** (37,684 and 37,774),
  mostly because of the same 108 lines: in December one configuration happened to have those
  8 options on. A valid array is not always better for line coverage.
- **The new tests add 9 lines** on each array and nothing on the default. They ran 68 times
  and passed every time. They check short error messages, not code that is still uncovered.
- **`http` on with `http-auth` off makes 35 to 170 of curl's own tests fail**, in all 11
  configurations of this kind. In the others at most 4 fail. 171 of the 175 different tests
  that fail there use authentication.
- **Test 1510 fails on all 15 builds that run it with `verbose` off**, and on none of the 14
  that run it with `verbose` on.
- **Breaking a silent rule is not noticed.** In all 8 configurations of
  `models/configs/silent-rules/` the build finished without an error, the feature was
  missing, and no existing test failed because of it.
- **Failures that are not about the configuration:** tests 20 and 507 fail because of our
  network. Test 1435 sometimes fails when several runs share the computer.

**How much the numbers move by themselves:** the default gave 37,186 lines in November and
37,193 now.

## How to reproduce

```sh
.venv/bin/python scripts/run_many.py <curl copies> -- models/configs/default-all-on.yaml \
  models/configs/valid-2way/*.yaml models/configs/valid-3way/*.yaml models/configs/silent-rules/*.yaml
.venv/bin/python scripts/config_tools.py merge combined-valid-2way results/valid2-??
.venv/bin/python scripts/config_tools.py merge combined-valid-2way-with-new results/valid2-??-with-new
.venv/bin/python scripts/config_tools.py merge combined-valid-3way results/valid3-??
.venv/bin/python scripts/config_tools.py merge combined-valid-3way-with-new results/valid3-??-with-new
```

---

# December 2026 numbers (arrays without the silent rules)

These numbers are correct for the configurations that were run. But those configurations did
not contain every possible pair and triple, because PICT did not know the silent rules.

The coverage statistics our advisor asked for:

1. the existing test suite on the default configuration,
2. the existing test suite together with the newly generated tests on the default
   configuration,
3. the existing test suite on all configurations of the 2-way and the 3-way covering
   array,
4. the existing test suite together with the newly generated tests on all
   configurations of the 2-way and the 3-way covering array.

For a set of configurations, a line, function or branch counts as covered if at least
one run covered it (`scripts/config_tools.py merge`).

## Results

| # | Tests | Configurations | Runs | Line coverage | Function coverage | Branch coverage |
|---|---|---|---|---|---|---|
| 1 | existing | default | 1 | 37,186 / 55,069 (67.53%) | 2,158 / 2,666 (80.95%) | 19,506 / 41,953 (46.49%) |
| 2 | existing + new | default | 1 | 37,186 / 55,069 (67.53%) | 2,158 / 2,666 (80.95%) | 19,506 / 41,953 (46.49%) |
| 3 | existing | 2-way covering array | 10 | 36,441 / 55,980 (65.10%) | 2,110 / 2,670 (79.03%) | 20,404 / 43,651 (46.74%) |
| 4 | existing + new | 2-way covering array | 10 | 36,452 / 55,980 (65.12%) | 2,110 / 2,670 (79.03%) | 20,412 / 43,651 (46.76%) |
| 3 | existing | 3-way covering array | 27 | 37,774 / 56,061 (67.38%) | 2,167 / 2,671 (81.13%) | 22,643 / 45,176 (50.12%) |
| 4 | existing + new | 3-way covering array | 27 | 37,783 / 56,061 (67.40%) | 2,167 / 2,671 (81.13%) | 22,650 / 45,176 (50.14%) |

The totals differ between rows because each build compiles different code: a set of
configurations that turns more options on and off compiles more lines in total.

- **The existing tests are curl's own test suite**, about 1,890 tests.
- **The new tests are the 5 tests written with AI so far** ([tests/generated/](../tests/generated/README.md)):
  - test9001 to test9004 (D7), one for each always-silent constraint;
  - test9005 (D11, round 1), for the interaction found in
    [docs/overlooked-interactions.md](../docs/overlooked-interactions.md): `--form` on a
    build without MIME.

What each set of new tests adds, in lines (branches in brackets):

| Configurations | D7 tests (9001-9004) | D11 test (9005) | All new tests |
|---|---|---|---|
| default | +0 | +0 | +0 |
| 2-way covering array | +7 (+6) | +4 (+2) | +11 (+8) |
| 3-way covering array | +5 (+6) | +4 (+1) | +9 (+7) |

## What the numbers show

### The 3-way covering array reaches the most code

- **More than the default:** It covers every line the default configuration covers,
  plus 588 more. Branch coverage is 50.1%, against 46.5% for the default.
- **More than the 2-way array:** It covers every line the 2-way array covers, plus
  1,333 more.
- **Why the 2-way array covers less than the default:** In each of its 10 rows about
  half of the options are off, and every option that is off also skips the tests that
  need it ([d10-results.md](d10-results.md)). With 27 rows, the 3-way array also has
  rows where most options are on. For example, `ca3-16` runs 1,415 tests.
- **Code only the covering arrays reach:** 540 of the 588 lines are not compiled in the
  default build at all. The two files with the most extra lines are `lib/md5.c` (150) and
  `lib/curl_sha512_256.c` (87), as in D10, together 40% of the 588. The rest is spread
  over many files.

### The new tests add almost nothing

- **Default configuration:** +0. All 5 tests are skipped there, because each one needs
  a feature that is off (`ldap`, TLS, HTTP or MIME), and the default configuration has
  everything on.
- **2-way covering array:** +11 lines, +8 branches. Task A estimated +4 branches for
  the D7 tests with its own method; branch counts across different builds are
  approximate.
- **3-way covering array:** +9 lines, +7 branches.
- **Where the added lines are:**
  - D7 tests: in curl's command-line tool (`src/tool_getparam.c` and
    `src/tool_helpers.c`), in the error path for an option whose feature is not built
    in. See [task-a-results.md](task-a-results.md).
  - test9005: 3 lines in `lib/mime.c` (the replacement functions used when MIME is not
    built in) and 1 line in `src/tool_formparse.c` (the line that reports "out of
    memory").
- **Why the gain is small:** These tests were written to check our constraints, not to
  reach uncovered code. Raising coverage is the goal of D11
  ([docs/coverage-criterion.md](../docs/coverage-criterion.md)).

### The D7 tests run exactly where their `<features>` line says

On the 27 configurations of the 3-way array, the 4 D7 tests ran 53 times and passed
every time. Each one ran exactly on the builds its `<features>` line asks for (0
differences from what the configuration files predict). On the 2-way array: 20 runs,
all passed ([task-a-results.md](task-a-results.md)).

The tests check what curl says when a feature is missing, not that it was asked for and
silently dropped. The constraint was really broken in 6 of the 20 runs on the 2-way array
and in 29 of the 53 runs on the 3-way array.

### test9005 fails where `verbose` is off

test9005 was run alone on all 38 configurations (default, 2-way, 3-way). It was
skipped on the 22 builds with MIME, as it should be. On the 16 builds without MIME:

| `verbose` | Builds | Result | curl's message |
|---|---|---|---|
| enabled | 9 (`ca-01`, `ca-04`, `ca-05`, `ca3-01`, `ca3-07`, `ca3-08`, `ca3-12`, `ca3-19`, `ca3-20`) | passed | `curl: (27) Out of memory` |
| disabled | 7 (`ca-09`, `ca-10`, `ca3-06`, `ca3-13`, `ca3-21`, `ca3-23`, `ca3-25`) | **failed** | `curl: (27) Error` |

- **Why:** With `verbose` off, curl leaves out its error messages to save space, and
  every error is reported as just "Error" (`curl_easy_strerror()` in
  `lib/strerror.c`). The exit code is still 27.
- **What it means:** The message depends on two options together: `mime` and `verbose`.
  The form API was off in all 16 builds, because C6 forbids it without MIME, but it does
  not matter: `--form` calls the MIME functions directly. test9005 was checked on 3
  builds before it was added, all with `verbose` on, so this did not show. The covering
  arrays found it because they also build combinations nobody picked by hand.
- **The fix:** add `verbose-strings` to the test's `<features>`, as 10 of curl's own
  tests do. The test then runs only where the message can appear. This will be done
  after the 16 December demo.
- **Coverage:** The failing runs still ran the same code, so the numbers above do not
  change.

### The HTTP authentication interaction shows up again

- **What we saw:** In the 3-way array, all 7 configurations with `http: enabled` and
  `http-auth: disabled` have 37 to 99 failing tests (`ca3-02`, `ca3-09`, `ca3-16`,
  `ca3-17`, `ca3-18`, `ca3-23`, `ca3-24`).
- **The other configurations:** These have at most 3 failures.
- **Why this matters:** This is the same interaction D10 found in the 2-way array, now
  confirmed in 7 more configurations.

Tests 20 and 507 failed again in several runs. As explained in
[d10-results.md](d10-results.md), they fail on a network that answers for host names
that do not exist, and the 3-way runs were made on that network.

## How it was measured

All runs on the same Mac (`Darwin arm64`, lcov 2.6, `curl-8_17_0`).

| Statistic | Runs | When |
|---|---|---|
| 1 | `results/default/` | D10, 25 November |
| 3, 2-way | `results/ca-01/` to `ca-10/` | D10, 24-25 November |
| 3, 3-way | `results/ca3-01/` to `ca3-27/` | 15-16 December (2 hours) |
| 2, 4 | the same runs, plus `results/<name>-only-generated/`: only the 4 D7 tests on the same configuration | 9 December (2-way), 15-16 December (default, 3-way) |
| 2, 4 | and `results/<name>-only-test9005/`: only test9005 on the same configuration | 16 December |

- **How statistics 2 and 4 were made:** The run of the existing tests was combined
  with a run of only the new tests on the same configuration.
- **Why this method:** Running both together gives the same coverage. In Task A,
  `ca-02` and `ca-08` gave exactly the same lines both ways.
- **What it avoids:** This way, a difference between two runs of the existing tests,
  such as the network, cannot be counted as a gain of the new tests.

The configurations are in `models/configs/` (`default.yaml`, `covering-array/`,
`covering-array-3way/`) and their "only new tests" versions next to them. How the 3-way
array was made and checked:
[models/covering-array/README.md](../models/covering-array/README.md#3-way-covering-array).

## How to reproduce

```sh
# statistic 3, 3-way: the existing tests on the 27 configurations
for i in $(seq -w 1 27); do
  scripts/run_config.sh models/configs/covering-array-3way/ca3-$i.yaml
done

# statistics 2 and 4: only the 4 D7 tests on the same configurations
cp tests/generated/test900{1,2,3,4} systems/curl/tests/data/
scripts/run_config.sh models/configs/default-only-generated.yaml 9001 9002 9003 9004
for i in $(seq -w 1 27); do
  scripts/run_config.sh models/configs/covering-array-3way-only-generated/ca3-$i-only-generated.yaml 9001 9002 9003 9004
done
rm systems/curl/tests/data/test900{1,2,3,4}

# statistics 2 and 4: only test9005 on default, 2-way and 3-way
cp tests/generated/test9005 systems/curl/tests/data/
for c in models/configs/default-only-test9005.yaml models/configs/covering-array-only-test9005/*.yaml \
         models/configs/covering-array-3way-only-test9005/*.yaml; do
  scripts/run_config.sh $c 9005
done
rm systems/curl/tests/data/test9005

# combined numbers
python3 scripts/config_tools.py merge combined-default-plus-generated results/default results/default-only-generated
python3 scripts/config_tools.py merge combined-covering-array results/ca-??
python3 scripts/config_tools.py merge combined-covering-array-plus-generated results/ca-?? results/ca-??-only-generated
python3 scripts/config_tools.py merge combined-covering-array-3way results/ca3-??
python3 scripts/config_tools.py merge combined-covering-array-3way-plus-generated results/ca3-?? results/ca3-??-only-generated
# with all new tests (the numbers in the results table)
python3 scripts/config_tools.py merge combined-default-plus-all-new results/default results/default-only-generated results/default-only-test9005
python3 scripts/config_tools.py merge combined-covering-array-plus-all-new results/ca-?? results/ca-??-only-generated results/ca-??-only-test9005
python3 scripts/config_tools.py merge combined-covering-array-3way-plus-all-new results/ca3-?? results/ca3-??-only-generated results/ca3-??-only-test9005
```

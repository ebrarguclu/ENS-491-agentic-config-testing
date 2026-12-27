# Demo, 16 December

This is the page we present from. It contains everything we did, what we measured and
what we found, with links to the files that hold the details.

| # | Part | Who |
|---|---|---|
| 1 | [The project and the configuration model](#1-the-project-and-the-configuration-model) | Safiye |
| 2 | [How the configurations were chosen: 2-way and 3-way covering arrays](#2-how-the-configurations-were-chosen-2-way-and-3-way-covering-arrays) | Ebrar |
| 3 | [The four coverage statistics](#3-the-four-coverage-statistics) | Rana |
| 4 | [Interactions the existing tests overlook](#4-interactions-the-existing-tests-overlook) | Ebrar |
| 5 | [Tests written with AI, and the D11 criterion](#5-tests-written-with-ai-and-the-d11-criterion) | Safiye |
| 6 | [Limitations](#6-limitations) | Safiye |
| 7 | [Next steps and questions](#7-next-steps-and-questions) | Safiye |

---

## 1. The project and the configuration model

**Question of the project:** when a program can be built with many options, do some
options break each other, do the existing tests notice it, and can an AI write the tests
that would?

### The system: curl

- curl (version `curl-8_17_0`) is a widely used program and library for transferring data
  over the network (HTTP, FTP, mail protocols and more).
- We chose it ([docs/selection.md](selection.md)) because it is open source, has many
  build options, and comes with its own test suite of about **1,890 tests**.

### The model: 22 options, 6 constraints

[models/curl.yaml](../models/curl.yaml) describes 22 build options, each `enabled` or
`disabled` (TLS: `openssl` or `none`):

| Group | Options |
|---|---|
| Protocols (11) | `http`, `ftp`, `smtp`, `imap`, `pop3`, `telnet`, `tftp`, `dict`, `mqtt`, `ldap`, `ldaps` |
| Features (9) | `proxy`, `cookies`, `http-auth`, `mime`, `form-api`, `alt-svc`, `hsts`, `ipv6`, `verbose` |
| Libraries (2) | `tls`, `zlib` |

It also describes 6 constraints between options. Each one was checked by running
curl's `configure` ([scripts/verify_curl_constraints.sh](../scripts/verify_curl_constraints.sh)).

| Constraint | Rule | What happens when it is broken |
|---|---|---|
| C1 | `ldaps` requires `ldap` | **silent**: the build continues without LDAPS |
| C2 | a TLS backend must be chosen | **error**: `configure` stops |
| C3 | `hsts` requires `tls` | **silent**: the build continues without HSTS |
| C4 | `hsts` requires `http` | **silent**: the build continues without HSTS |
| C5 | `alt-svc` requires `http` | **silent**: the build continues without Alt-Svc |
| C6 | `form-api` requires `mime` | **error** if the form API is asked for explicitly, **silent** if it is left at its default |

The silent constraints are what this project studies: the user asks for a feature, the
build succeeds, and the feature is not there.

- **Full configurations:** every configuration gives a real value to all 22 options,
  never `auto` ([models/schema.md](../models/schema.md#full-configurations)).
- **The default configuration:** curl built with no option changed. Almost everything is
  on.

### How a configuration is measured

[scripts/run_config.sh](../scripts/run_config.sh) takes one configuration file and:

1. builds curl with those options (`configure` and `make`),
2. runs curl's test suite (or only the tests given to it),
3. measures coverage with gcov and lcov, and writes `results/<name>/summary.json`.

Three kinds of coverage are measured:

| Coverage | Question it answers |
|---|---|
| Line | Which lines of curl's code ran during the tests? |
| Function | Which functions were called at least once? |
| Branch | For every decision (`if`, `switch`), did both outcomes happen? |

For a set of configurations, a line or branch counts as covered if any of the runs
covered it ([scripts/config_tools.py](../scripts/config_tools.py) `merge`).

### Where we are

| Deliverable | What | Status |
|---|---|---|
| D1-D4 | Repository, choice of curl, configuration model | done |
| D5-D6 | Build-and-measure script, first coverage numbers (8 hand-picked configurations) | done |
| D7-D8 | 4 tests written with AI, first demo | done |
| D9 | Full configurations and a 2-way covering array | done |
| D10 | All covering-array configurations run, branch coverage, combined coverage, run-to-run difference | done |
| D11 | AI test-writing loop | started (round 1: test9005) |
| D12-D13 | Evaluation, final report | planned |

---

## 2. How the configurations were chosen: 2-way and 3-way covering arrays

### Why a covering array

- 22 options with 2 values each give 2^22 ≈ **4.2 million** different builds. One build
  and test run takes about 5 minutes, so all of them would take about 40 years.
- Most failures caused by options come from 2 or 3 options together. A covering array
  picks a small set of configurations in which every combination of 2 (or 3) option
  values appears at least once.

### The two arrays

| | 2-way | 3-way |
|---|---|---|
| What is guaranteed | every **pair** of option values appears in at least one configuration | every **triple** of option values appears in at least one configuration |
| Configurations | **10** (`ca-01` to `ca-10`) | **27** (`ca3-01` to `ca3-27`) |
| Combinations to cover | 923 | 12,280 |
| Rows that hit a silent constraint of our model (C1, C3, C4, C5) | 6 of 10 | 15 of 27 |
| Rows whose build misses something we asked for, counting the rules our model does not have yet ([section 6](#6-limitations)) | 7 of 10 | 16 of 27 |
| Files | [models/configs/covering-array/](../models/configs/covering-array/) | [models/configs/covering-array-3way/](../models/configs/covering-array-3way/) |

- **Tool:** Microsoft's PICT (v3.7.4), open source. Input:
  [models/covering-array/curl.pict.txt](../models/covering-array/curl.pict.txt),
  written from our model by [scripts/covering_array.py](../scripts/covering_array.py).
- **Constraints given to PICT:** only C6 (`form-api: enabled` requires `mime:
  enabled`), because a configuration that breaks an error constraint does not build.
  C2 needs no PICT rule, since `tls` only has its two real values. The silent
  constraints were **left in on purpose**, because they are what we study.
- **Independent check:** `covering_array.py verify` recomputes, from the model alone,
  every pair (or triple with `--strength 3`) that must appear, and checks each one
  without relying on PICT:

  ```
  2-way: All 923 required option-value pairs are covered by at least one configuration.
  3-way: All 12280 required option-value 3-way combinations are covered by at least one configuration.
  ```

  12,280 = C(22,3) × 8 − 40 (the combinations with `form-api: enabled` and
  `mime: disabled`). PICT reports the same number. The 2-way array fails the 3-way
  check (2,300 combinations missing), so the check really tests something.
- **Smallest array:** we tried 200 random seeds for the 3-way array; none gave fewer than
  27 configurations.

Details: [models/covering-array/README.md](../models/covering-array/README.md).

---

## 3. The four coverage statistics

You asked for coverage:

1. of the existing test suite on the default configuration,
2. of the existing test suite together with the newly generated tests on the default
   configuration,
3. of the existing test suite on all configurations of the 2-way and 3-way covering arrays,
4. of the existing test suite together with the newly generated tests on all
   configurations of the 2-way and 3-way covering arrays.

- **Existing tests:** curl's own test suite, about 1,890 tests.
- **New tests:** the 5 tests written with AI so far: test9001 to test9004 (D7) and
  test9005 (D11, round 1).

### Results

| # | Tests | Configurations | Runs | Line coverage | Function coverage | Branch coverage |
|---|---|---|---|---|---|---|
| 1 | existing | default | 1 | 37,186 / 55,069 (67.53%) | 2,158 / 2,666 (80.95%) | 19,506 / 41,953 (46.49%) |
| 2 | existing + new | default | 1 | 37,186 / 55,069 (67.53%) | 2,158 / 2,666 (80.95%) | 19,506 / 41,953 (46.49%) |
| 3 | existing | 2-way covering array | 10 | 36,441 / 55,980 (65.10%) | 2,110 / 2,670 (79.03%) | 20,404 / 43,651 (46.74%) |
| 4 | existing + new | 2-way covering array | 10 | 36,452 / 55,980 (65.12%) | 2,110 / 2,670 (79.03%) | 20,412 / 43,651 (46.76%) |
| 3 | existing | 3-way covering array | 27 | 37,774 / 56,061 (67.38%) | 2,167 / 2,671 (81.13%) | 22,643 / 45,176 (50.12%) |
| 4 | existing + new | 3-way covering array | 27 | 37,783 / 56,061 (67.40%) | 2,167 / 2,671 (81.13%) | 22,650 / 45,176 (50.14%) |

The totals differ between rows because each build compiles different code: a set of
builds that turns options both on and off compiles more lines in total.

### Finding 1: the 3-way covering array reaches the most code

| Comparison | Lines covered by the first and not by the second | The other way round |
|---|---|---|
| 3-way vs default | **588** | 0 |
| 3-way vs 2-way | **1,333** | 0 |

- The 3-way array covers **every line the default covers, plus 588 more**, and every
  line the 2-way array covers, plus 1,333 more.
- Branch coverage: **50.1%** for the 3-way array, 46.5% for the default.
- **540 of the 588 lines are not compiled in the default build at all**, so no test can
  reach them there. The other 48 are compiled in the default build, but its tests do not
  reach them.
- The two files with the most extra lines are `lib/md5.c` (150) and
  `lib/curl_sha512_256.c` (87), together 237 lines (40%). They contain curl's own MD5 and
  SHA-512/256 code, which is used only when curl is built without OpenSSL. The rest is
  spread over many files.

### Finding 2: the 2-way array covers less than the default

- In each of its 10 configurations about half of the options are off, and every option
  that is off also makes the tests that need it skip. For example, `ca-08` runs only 170
  of the 1,890 tests.
- Some tests need several features on at the same time, and no 2-way row has all of
  them on.
- A 2-way covering array guarantees every pair of values. It does not try to maximise
  coverage. With 27 rows, the 3-way array also has rows where most options are on
  (`ca3-16` runs 1,415 tests).

### Finding 3: the new tests add almost nothing

| Configurations | D7 tests (9001-9004) | D11 test (9005) | All new tests |
|---|---|---|---|
| default | +0 | +0 | +0 lines |
| 2-way covering array | +7 (+6 branches) | +4 (+2 branches) | **+11 lines** (+8 branches) |
| 3-way covering array | +5 (+6 branches) | +4 (+1 branch) | **+9 lines** (+7 branches) |

- **Default:** all 5 tests are skipped there. Each needs a feature that is off (`ldap`,
  TLS, HTTP or MIME), and the default has everything on. Any test for a silent
  constraint behaves like this: a silent constraint only fires when an option is off.
- **Where the added lines are:**
  - D7 tests: in the command-line tool, in the "this build does not support this option"
    error path (`src/tool_getparam.c`, `src/tool_helpers.c`).
  - test9005: 3 lines in `lib/mime.c` (the replacement functions used when MIME is not
    built in) and the line in `src/tool_formparse.c` that reports "out of memory".
- **Why so little:** the D7 tests were written to check our constraints, not to reach
  uncovered code. This is why D11 starts from uncovered code (section 5).

### How the gain of the new tests was measured

- For each configuration, the run of the existing tests was combined with a run of
  **only the new tests** on the same configuration (`results/<name>-only-generated/`,
  `results/<name>-only-test9005/`).
- This gives the same result as running everything together: in Task A, `ca-02` and
  `ca-08` gave exactly the same lines both ways.
- It also keeps other differences out of the gain. Running the same configuration twice
  (D10, `ca-03`) changed the total by 2 lines and 4 branches, with 10 lines and 12
  branches changing state; and a different network changed tests 20 and 507 (section 6).
- All runs were made on the same Mac (`Darwin arm64`, lcov 2.6). The 27 3-way runs took
  2 hours; the "only new tests" runs about 1 minute each.

Details and commands to reproduce: [results/coverage-statistics.md](../results/coverage-statistics.md),
[results/d10-results.md](../results/d10-results.md),
[results/task-a-results.md](../results/task-a-results.md).

---

## 4. Interactions the existing tests overlook

### 4.1 HTTP on, HTTP authentication off

| Array | Configurations with `http: enabled` and `http-auth: disabled` | Failing tests |
|---|---|---|
| 2-way | `ca-01`, `ca-03`, `ca-06` | 78, 97, 37 |
| 3-way | `ca3-02`, `ca3-09`, `ca3-16`, `ca3-17`, `ca3-18`, `ca3-23`, `ca3-24` (7 of 7) | 37 to 99 |

- All other configurations have at most 3 failing tests.
- Most of the failing tests send a user name and password. curl did not send the
  expected `Authorization` header, but the tests' `<features>` do not say they need HTTP
  authentication, so they run and fail instead of being skipped.
- None of the 8 hand-picked configurations could show this, because none turns
  `http-auth` off. The covering arrays did.

### 4.2 The silent constraints

[tests/existing/stage2-analysis.md](../tests/existing/stage2-analysis.md): none of
curl's ~1,890 tests checks any of our 6 constraints across builds.

| Constraint | What our tests check now |
|---|---|
| C1, C3, C4, C5 | test9001 to test9004 (D7): what curl says when the feature is missing |
| C6, silent case | test9005 (D11, round 1): what curl says when the feature is missing |
| C2 | nothing: it stops `configure`, so there is no curl to test; it needs a different kind of test |

These tests do **not** check that a feature was asked for and then silently dropped. For
example, test9001 runs on every build without LDAP, whether or not LDAPS was asked for.

### 4.3 C6's silent case: a misleading error

[docs/overlooked-interactions.md](overlooked-interactions.md):

- Building with `--disable-mime` alone also removes the form API, with no warning.
- On such a build, `curl --form "field=value" http://...` stops with
  **`curl: (27) Out of memory`**, before any connection.
- The real reason is that MIME is not built in. When MIME is missing, `lib/mime.c` uses
  replacement functions that return nothing, and the command-line tool
  (`src/tool_formparse.c`) reads that as a failed memory allocation.
- For the other silent constraints curl prints a clear "the installed libcurl version
  does not support this". `--form` has no such check.

### 4.4 New: the message also depends on `verbose`

test9005 was run alone on all 38 configurations:

| Builds | Count | Result | curl's message |
|---|---|---|---|
| with MIME | 22 | skipped (correct) | — |
| without MIME, `verbose` on | 9 | **passed** | `curl: (27) Out of memory` |
| without MIME, `verbose` off | 7 (`ca-09`, `ca-10`, `ca3-06`, `ca3-13`, `ca3-21`, `ca3-23`, `ca3-25`) | **failed** | `curl: (27) Error` |

- With `verbose` off, curl leaves out its error messages to save space and reports every
  error as just "Error" (`curl_easy_strerror()` in `lib/strerror.c`). The exit code is
  still 27.
- So the message depends on **two options together**: `mime` and `verbose`. The form API
  was off in all 16 builds, because C6 forbids it without MIME, but it does not matter:
  `--form` calls the MIME functions directly.
- test9005 had been checked on 3 builds before it was added, all with `verbose` on. The
  covering arrays found the problem because they also build combinations nobody picks
  by hand.
- **Fix:** add `verbose-strings` to the test's `<features>`, as 10 of curl's own tests
  do. It will be done after this demo. The coverage numbers do not change, since the
  failing runs ran the same code.

---

## 5. Tests written with AI, and the D11 criterion

### The 5 tests so far

All are in curl's own test format, in [tests/generated/](../tests/generated/README.md).
`<features>` makes a test run only on builds where its constraint applies; the expected
output was copied from real runs, not written from memory.

| Test | Constraint | Runs only on | Command | Expected |
|---|---|---|---|---|
| test9001 | C1 | builds without LDAP (`!ldap`) | `curl ldaps://...` | exit 1, `Protocol "ldaps" not supported` |
| test9002 | C3 | builds without TLS (`!SSL`) | `curl --hsts ...` | exit 2, "the installed libcurl version does not support this" |
| test9003 | C4 | builds without HTTP (`!http`) | `curl --hsts ...` | exit 2, same message |
| test9004 | C5 | builds without HTTP (`!http`) | `curl --alt-svc ...` | exit 2, same message |
| test9005 | C6, silent case | builds without MIME (`!Mime`) | `curl --form ...` | exit 27, `curl: (27) Out of memory` |

Where they ran:

| Test set | Configurations | Runs | Passed |
|---|---|---|---|
| test9001-9004 | 2-way | 20 | 20 |
| test9001-9004 | 3-way | 53 | 53 |
| test9005 | default, 2-way, 3-way | 16 | 9 (see 4.4) |

Every test ran exactly on the builds its `<features>` line asks for. That is not the same
as the constraint being broken there: of the test9001-9004 runs, the constraint was really
broken (the feature was asked for and silently dropped) in 6 of 20 on the 2-way array and
29 of 53 on the 3-way array.

### The D11 coverage criterion

[docs/coverage-criterion.md](coverage-criterion.md):

> For a target interaction (two or more options whose combination decides what code
> runs), in a configuration where it holds, every branch that depends on it and is still
> uncovered must be reached on both its true and its false side by at least one new
> test.

A generated test is **kept** only if:

1. it passes on a real build with curl's own test runner,
2. it is skipped on a build where the interaction does not hold,
3. the specific lines it was aimed at change from uncovered to covered, by more than
   the run-to-run difference measured in D10.

The same file has the prompt template given to the LLM. test9005 is the first test
written with it.

---

## 6. Limitations

- **Our model misses some silent rules.** In curl's code, `cookies`, `http-auth` and
  `form-api` are also turned off when `http` is off (`lib/curl_setup.h`, lines 287-298),
  and `mime` is only compiled if at least one of `http`, `smtp` and `imap` is on
  (`lib/mime.h`, line 136). None of these is in our 6 constraints.
- **The covering arrays cover fewer combinations in the real builds than on paper.** All
  37 configurations built, but only 3 of 10 (2-way) and 11 of 27 (3-way) contain
  everything we asked for. `verify` reads the configuration files, not the builds.
  Counting what is really in the builds, with the missing rules above included:

  | Array | Combinations that are possible | Really covered | Not covered |
  |---|---|---|---|
  | 2-way, pairs | 916 | 876 | 40 |
  | 3-way, triples | 12,012 | 11,402 | 610 |

  The coverage percentages in section 3 are measured on the real builds and do not change.
- **The default configuration cannot show a gain** from tests for silent constraints,
  because nothing is off in the default build.
- **Branch totals across different builds are approximate.** The same `if` can be
  compiled differently in two builds, so combined branch numbers are less exact than
  line numbers.
- **Network:** tests 20 and 507 expect a host name that does not exist to fail. On the
  network of most of our runs, the router answers for such names, so they fail; on
  another network (9 December) they passed.
- **Test 1510** fails in a few configurations, and we have not looked into it yet.
- **test9005** needs the `verbose-strings` fix (section 4.4).
- **One machine:** all numbers come from one Mac. Linux numbers are not mixed in.

---

## 7. Next steps and questions

### Next steps

1. Fix test9005 and re-run it on the 16 builds without MIME.
2. Continue the D11 loop, one round at a time: pick a target interaction, list its
   uncovered branches, ask the LLM for tests, keep only the ones that pass the three
   rules, measure again, and log every round.
3. D12: evaluate each round's gain against the covering arrays alone and against the
   run-to-run difference.
4. D13: final report and presentation.

### Questions for you

1. The 3-way array covers clearly more than the 2-way array. Should we keep both, or
   use only 3-way from now on?
2. Tests for silent constraints cannot raise coverage on the default configuration.
   Should D11 also target uncovered code that exists in the default build?
3. Which stopping rule should the D11 loop use: a fixed number of rounds, or stopping
   when a round adds less than the run-to-run difference?
4. Is our coverage criterion (section 5) what you had in mind?

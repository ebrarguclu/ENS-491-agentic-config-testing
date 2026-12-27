# Task A: the D7 tests on the covering array

Our 4 additional tests from D7 ([test9001](../tests/generated/test9001) to
[test9004](../tests/generated/test9004)) were run together with curl's own tests on all
10 configurations of the covering array, and we measured what they add to the coverage
of D10. This is step 5 and 6 of the flow our supervisor asked for on 2 December: combine
the additional tests with the existing ones, run them on the selected configurations and
show the coverage gain.

## What was run

All runs on the same Mac as D10 (`Darwin arm64`, lcov 2.6, `curl-8_17_0`), on 9 December
2026.

| Run | Tests | Configurations | Results |
|---|---|---|---|
| before | curl's ~1,890 tests | `ca-01` to `ca-10` (D10, 24-25 November) | `results/ca-XX/` |
| after | curl's tests + test9001-9004 | the same 10, named `ca-XX-plus-generated` | `results/ca-XX-plus-generated/` |
| only new tests | test9001-9004 alone | the same 10, named `ca-XX-only-generated` | `results/ca-XX-only-generated/` |

The configuration files of the "after" runs are in
[models/configs/covering-array-plus-generated/](../models/configs/covering-array-plus-generated/).
The "only new tests" files are in
[models/configs/covering-array-only-generated/](../models/configs/covering-array-only-generated/).
Both differ from the D10 files only in their `name`, and the `configure` flags and the
`curl --version` of every build are the same as in D10.

## Where the new tests ran

Each test declares the feature it needs to be missing (`<features>`), so it runs only on
builds where its constraint applies. We predicted where each test should run from the
configuration files before the runs, and the result matched exactly:

| Configuration | Ran (all passed) | Skipped |
|---|---|---|
| ca-01 | 9001, 9002 | 9003, 9004 |
| ca-02 | 9003, 9004 | 9001, 9002 |
| ca-03 | 9001 | 9002, 9003, 9004 |
| ca-04 | 9002, 9003, 9004 | 9001 |
| ca-05 | 9001, 9003, 9004 | 9002 |
| ca-06 | 9002 | 9001, 9003, 9004 |
| ca-07 | 9001, 9002 | 9003, 9004 |
| ca-08 | 9003, 9004 | 9001, 9002 |
| ca-09 | 9002 | 9001, 9003, 9004 |
| ca-10 | 9001, 9003, 9004 | 9002 |

In total the new tests ran 20 times and passed 20 times. No existing test changed from
passing to failing.

## What the new tests add

A line counts as added by our tests if the "only new tests" run covers it and the D10 run
of the same configuration does not.

| Configuration | Lines covered before (D10) | Lines added | Branches added |
|---|---|---|---|
| ca-01 | 30,324 / 45,249 | +3 | +3 |
| ca-02 | 14,764 / 34,606 | +7 | +7 |
| ca-03 | 27,492 / 45,297 | 0 | 0 |
| ca-04 | 18,804 / 31,547 | +6 | +5 |
| ca-05 | 16,146 / 34,133 | +7 | +5 |
| ca-06 | 29,131 / 42,775 | +3 | +3 |
| ca-07 | 31,033 / 44,980 | +3 | +3 |
| ca-08 | 12,988 / 31,192 | +7 | +7 |
| ca-09 | 24,433 / 38,822 | +3 | +3 |
| ca-10 | 21,158 / 37,009 | +7 | +5 |
| **All 10 combined** | **36,441 / 55,980** | **+7** | **+4** |

All added lines are in curl's command-line tool, in the error path for an option whose
feature is not built in:

- `src/tool_getparam.c` lines 2550-2560: `--alt-svc` and `--hsts` when the feature is
  missing (test9003, test9004).
- `src/tool_getparam.c` lines 2939-2940: an option that needs TLS on a build without TLS
  (test9002).
- `src/tool_helpers.c` line 52: the message "the installed libcurl version does not
  support this".

Combined over the 10 configurations the gain is only +7 lines (65.10% to 65.11%),
because the same few lines are added in several configurations. Branch numbers across
different builds are approximate (see [d10-results.md](d10-results.md)), so the combined
+4 branches is approximate too.

test9001 (C1, `ldaps` without `ldap`) adds nothing: the code it reaches is already covered
by curl's own tests in every configuration where it runs.

## Why the "after" runs differ by more than this

Comparing the "after" runs directly with D10 shows larger differences, for example +38 and
-19 lines in `ca-01`. These come from the network, not from our tests:

- Tests 20 and 507 failed in D10 because the home network answered for host names that do
  not exist. On 9 December the runs were on another network, and both tests passed. This
  confirms the explanation in [d10-results.md](d10-results.md).
- The other changed lines are in name resolution and connection code (`lib/hostip.c`,
  `lib/multi.c`, `lib/cf-socket.c`, `lib/asyn-thrdd.c`), which test9001-9004 never reach.
- In `ca-02` and `ca-08`, where no network test runs, the "after" run differs from D10
  only by the 7 lines our tests add, with nothing lost.

This is why we measured the new tests alone: comparing two full runs made on different
days mixes in everything else that changed.

Test 1510 still fails in `ca-07` and `ca-09`; we have not looked into it.

## What this means

- The 4 tests run exactly on the builds their `<features>` line asks for, and pass. They
  check what curl says when the feature of C1, C3, C4 or C5 is missing. They do not check
  that the feature was asked for and silently dropped: that really happened in 6 of the 20
  runs.
- They add very little coverage: 0 to 7 lines per configuration and 7 lines over the
  whole covering array. They were written to check constraints, not to reach uncovered
  code.
- To raise coverage, the next tests have to be aimed at uncovered code. This is the plan
  for D11: give the LLM a coverage criterion and the code that is still not covered.

## How to reproduce

```sh
cp tests/generated/test900{1,2,3,4} systems/curl/tests/data/
for i in 01 02 03 04 05 06 07 08 09 10; do
  scripts/run_config.sh models/configs/covering-array-plus-generated/ca-$i-plus-generated.yaml
done
# "only new tests": the same configurations with another name, and the 4 test numbers
for i in 01 02 03 04 05 06 07 08 09 10; do
  scripts/run_config.sh models/configs/covering-array-only-generated/ca-$i-only-generated.yaml 9001 9002 9003 9004
done
rm systems/curl/tests/data/test900{1,2,3,4}
```

The 10 "after" runs took 41 minutes, the 10 "only new tests" runs 10 minutes.

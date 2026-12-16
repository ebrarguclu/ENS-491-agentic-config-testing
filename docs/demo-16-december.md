# Demo, 16 December: walkthrough on GitHub

In this demo we show our advisor the four coverage statistics he asked for, how the
configurations were chosen, which interaction the existing tests overlook, and the
first test written for it in D11. Everything is shown from `main` on GitHub, in the
order below.

| # | Page | Topic | Who |
|---|---|---|---|
| 1 | [README.md](../README.md) | Where the project stands | Safiye |
| 2 | [models/covering-array/README.md](../models/covering-array/README.md) | How the 2-way and 3-way covering arrays were made | Ebrar |
| 3 | [results/coverage-statistics.md](../results/coverage-statistics.md) | The four statistics (main page) | Rana |
| 4 | [docs/overlooked-interactions.md](overlooked-interactions.md) | The interaction the existing tests overlook | Ebrar |
| 5 | [docs/coverage-criterion.md](coverage-criterion.md) and [tests/generated/](../tests/generated/README.md) | The criterion given to the LLM, and test9005 | Safiye |
| 6 | [docs/plan-d9-d13.md](plan-d9-d13.md) | Next steps and our questions | Safiye |

## 1. README: where we are

Open the repository's front page.

- curl, 22 build options, 6 constraints between them, every rule checked by running
  curl's `configure`.
- Deliverables table: D1 to D10 done. D11 (the AI test-writing loop) has started.

## 2. How the configurations were chosen

Open `models/covering-array/README.md`.

- 22 on/off options give about 4.2 million possible builds, so we use covering arrays.
- **2-way:** 10 configurations. Every pair of option values appears in at least one of
  them. **3-way:** 27 configurations. Every combination of three option values appears.
- Both were made with PICT, and a separate script checks every pair or triple again,
  without trusting PICT's own output.
- The silent constraints were kept in on purpose, because they are what we study.

## 3. The four statistics (main page)

Open `results/coverage-statistics.md` and stay on the results table.

| # | Tests | Configurations | Line coverage | Branch coverage |
|---|---|---|---|---|
| 1 | existing | default | 67.53% | 46.49% |
| 2 | existing + new | default | 67.53% | 46.49% |
| 3 | existing | 2-way (10) | 65.10% | 46.74% |
| 4 | existing + new | 2-way (10) | 65.12% | 46.76% |
| 3 | existing | 3-way (27) | 67.38% | 50.12% |
| 4 | existing + new | 3-way (27) | 67.40% | 50.14% |

What to point out:

- **The 3-way array reaches the most code.** It covers every line the default covers,
  plus 588 more, and its branch coverage is 50.1% against 46.5%.
- **The 2-way array covers a bit less than the default**, because in each row about half
  of the options are off, and every option that is off also skips its tests.
- **The new tests add almost nothing:** the 5 tests (D7's 4 and test9005) add +0 lines
  on the default, +11 on the 2-way array, +9 on the 3-way array. The D7 tests were
  written to check our constraints, not to reach uncovered code. That is the reason for
  D11.
- **HTTP on with HTTP authentication off** makes 37 to 99 tests fail instead of being
  skipped, in all 7 such configurations of the 3-way array. The existing tests do not
  declare that they need HTTP authentication.
- All runs were made on the same Mac.

The "existing + new" rows include test9005.

## 4. The overlooked interaction

Open `docs/overlooked-interactions.md`.

- Of our 6 constraints, C6 ("the form API requires MIME") was the one left without a
  test after D7.
- Its silent case: building with `--disable-mime` alone also removes the form API,
  without any warning.
- What we found when we ran it: `curl --form ...` on such a build stops with
  `curl: (27) Out of memory`. That is the wrong message. The real reason is that MIME
  is not built in, but the command-line tool reads the missing feature as a failed
  memory allocation.
- No test in curl's suite or in our D7 tests covered this.

## 5. The criterion and the first D11 test

Open `docs/coverage-criterion.md`, then `tests/generated/README.md` and
[test9005](../tests/generated/test9005).

- The criterion: target code that is still not covered and is only reachable through an
  option interaction. A test is kept only if it passes on a real build and is skipped
  where the interaction does not hold.
- test9005 was written with the LLM prompt template for the C6 silent case:
  - `<features>!Mime</features>`: it runs only on a build without MIME.
  - Command: `curl --form "field=value"` against a port nobody listens on, because the
    error comes before any connection.
  - It expects exit code 27 and `curl: (27) Out of memory`, copied from a real run.
- Checked on real builds (see the README): it passes on MIME-off builds and is skipped
  on a normal build.
- **What the covering arrays found:** on all 38 configurations it was skipped on the 22
  builds with MIME. Of the 16 without MIME, it passed on the 9 with `verbose` on and
  failed on the 7 with `verbose` off, where curl prints only `curl: (27) Error`. So the
  message depends on three options together. The 3 builds the test was checked on all
  had `verbose` on; the covering arrays built the combination nobody picked by hand.
  The fix (add `verbose-strings` to `<features>`, as 10 of curl's own tests do) comes
  after the demo. Details: `results/coverage-statistics.md`.

## 6. Next steps and questions

Open `docs/plan-d9-d13.md`.

- Continue the D11 loop: next targets from the overlooked-interactions report, one
  round at a time, each round logged.
- Questions for our advisor:
  - Is 3-way enough, now that we have seen what it adds over 2-way?
  - The new tests barely raise coverage on the default configuration, because the
    interactions we target only exist when an option is off. Should D11 also target
    code that exists in the default build?
  - Which stopping rule should the D11 loop use?

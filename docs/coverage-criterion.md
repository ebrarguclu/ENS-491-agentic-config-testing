# Coverage criterion and LLM prompt template (D11, Task C)

Owners: Ebrar, Safiye. For the 9 December meeting, to be confirmed with the advisor
(roadmap document, "Coverage kriteri (C): öneri").

This answers two of the advisor's open questions ("Which interactions are being
overlooked by the existing test suite?" is Task B, `docs/overlooked-interactions.md`,
Safiye's, not yet pushed as of this writing): **what coverage criterion will we
give the LLM, and which generated tests do we keep.**

## Why "one test per constraint" is not the criterion

D7 wrote 4 tests (`test9001`-`test9004`), one for each always-silent constraint (C1,
C3, C4, C5) — see [tests/generated/README.md](../tests/generated/README.md). [Task
A](../results/task-a-results.md) just ran these on all 10 covering-array
configurations and measured what they add: **0 to 7 lines per configuration, +7
lines combined over all 10** (65.10% → 65.11%). They do what they were written for
(each constraint now has a test that asserts its documented behavior, see
[tests/existing/stage2-analysis.md](../tests/existing/stage2-analysis.md)), but they
were aimed at *constraints*, not at *uncovered code*, and the code they reach
(`src/tool_getparam.c`'s shared "this build does not have the feature this flag
needs" error path) was already mostly covered by curl's own tests through other
branches.

So "write a test for each modeled constraint" is a valid way to get *some* new
tests, but it is not a criterion for raising coverage, and should not be D11's
criterion. D11 has to start from **code that is still not covered**, which is what
the advisor asked for on 2 December (roadmap document, step 4: "LLM'e bir coverage
kriteri ver ve bu etkileşimler için ek testler ürettir").

## The coverage criterion

> For a target interaction *I* (two or more build options whose combination
> determines what code runs, identified in Task B's
> `docs/overlooked-interactions.md`): in a configuration where *I* holds, every branch that (a) depends on *I* and (b)
> is still uncovered in the combined coverage of our existing runs (`results/`,
> `scripts/config_tools.py merge`), must be reached on **both** its true and false
> side by at least one new test.

A generated test is **kept** only if all of the following hold:

1. **It passes for real.** Run against an actually-built curl, with curl's own test
   runner (`perl runtests.pl -a -n <number>`), result `OK` — not a guess about what
   curl "should" do.
2. **It is correctly skipped where it doesn't apply.** Same check D7 already does:
   run it against a build where the targeted interaction does *not* hold and
   confirm `SKIPPED`, so a test that "passes" only by always running (or always
   skipping) is caught before being kept.
3. **Its target lines actually flip from uncovered to covered.** Diff the
   `coverage/lcov.info` of the same configuration with and without the new test
   (same method as [tests/generated/before-after.md](../tests/generated/before-after.md)),
   and check **the specific lines/branches the test was aimed at**, not only the
   net total. This matters because of what D10 already measured
   ([results/d10-results.md](../results/d10-results.md), "Run-to-run difference"):
   running the same configuration twice changed the net line count by only 2, but
   10 individual lines flipped state between the two runs. A test whose *net*
   coverage gain is small but whose *target* lines are confirmed newly-covered is
   real; a test whose target lines did not move, even if the net total went up by
   a couple of lines elsewhere, is not — it should be revisited (wrong target
   lines, or the code is not reachable the way we assumed) rather than counted as
   a win.
4. **The gain is reported honestly**, the same way [Task
   A](../results/task-a-results.md) did: a table of lines/branches added per
   configuration, not just a headline percentage, and an explicit note when a
   gain is at or below the ~2-line/~10-line noise band from D10.

One difference from D7's own workflow: D7's `<verify>` blocks were filled in from a
real run *of behaviour we had already predicted correctly* (the constraint's
documented effect). For D11, we do not know in advance whether the LLM's guess at
the target code's behaviour is right, so the process below treats the LLM's first
`<verify>` block as a draft, not a fact, and corrects it against a real run before
anything is kept — same underlying rule as the rest of this project ("nothing is
accepted until it has been checked with a tool"), applied to a case where we don't
already know the answer.

## What the LLM needs, and from where

| Input | Where it comes from |
|---|---|
| The interaction and its uncovered code | Task B's `docs/overlooked-interactions.md` — file, lines, which two (or more) options |
| The exact configuration to build | one of `models/configs/full/*.yaml` or `models/configs/covering-array/*.yaml` |
| curl's test format | `tests/data/testNNNN`, [FILEFORMAT.md](https://github.com/curl/curl/blob/curl-8_17_0/docs/tests/FILEFORMAT.md) |
| A worked example in that format | [tests/generated/test9001](../tests/generated/test9001) |
| The next free test number | 9005 (9001-9004 are taken, see [tests/generated/README.md](../tests/generated/README.md)) |

## Prompt template

```text
You are writing a new test for curl's own test suite (curl-8_17_0,
`tests/data/testNNNN` format, see FILEFORMAT.md).

We build curl with this configuration (all 22 options have an explicit value):

{config_yaml}

Coverage data from this configuration (and others) shows the following code is
NOT currently executed by any existing test:

- File: {target_file}
- Lines: {target_lines}
- What this code appears to do, based on reading it: {target_code_description}

We believe this code is reachable only because of this option interaction:
{interaction_description}

(worked example, so you can see the test format and the level of detail expected:)
{contents of tests/generated/test9001}

Write one new curl test, saved as test{next_number}, that:
1. Builds and runs only against a curl matching the configuration above (use a
   <features> block so it automatically skips on a build where the interaction
   does not hold — the same mechanism test9001 uses).
2. Uses a real curl command/option that should make execution reach the target
   lines, on both the true and false side of every branch listed, as the lines
   permit — one test, or say if you think more than one is needed.
3. Gives your best guess at the <verify> block (errorcode, stdout, stderr), but
   label it clearly as UNVERIFIED. We will run this for real and correct it
   before it is kept, so an exactly-right guess is not required.
4. Explains in one or two sentences why you expect this specific command to
   reach the target lines, so we can tell a good guess from a lucky one.
```

## From a draft test to a kept test

```sh
# 1) stage the new test(s), numbered from 9005
cp <new-test-file> tests/generated/test9005
cp tests/generated/test9005 systems/curl/tests/data/

# 2) build curl with the exact configuration the test targets, then run it for real
bash scripts/run_config.sh <the-same-config.yaml> 9005
#    -> read the actual result; if not OK, fix <verify> to match what really
#       happened (never adjust the test to match a guess), and run again

# 3) confirm the opposite direction: build a config where the interaction does
#    NOT hold, and confirm the test is SKIPPED there, not silently failing/passing

# 4) before/after coverage, same configuration, with and without the test present
bash scripts/run_config.sh <config>-before.yaml         # test absent
bash scripts/run_config.sh <config>-plus-9005.yaml      # test present
python3 scripts/config_tools.py merge <name> results/<config>-before results/<config>-plus-9005 results/<out>
#    -> compare coverage/lcov.info of the two runs; confirm the exact target
#       lines/branches moved from uncovered to covered, not just the net total

# 5) write it up the same way tests/generated/README.md and before-after.md do:
#    a table row (constraint/interaction, build needed, what it asserts), and a
#    before/after coverage table entry, for every test actually kept
```

## Worked example of the template (illustrative, not yet confirmed)

We do not have Task B's list yet, so there is no confirmed target to hand the LLM
right now. One real lead already exists in data we already collected, without
duplicating Task B's job of confirming it:
[results/d10-results.md](../results/d10-results.md) ("Combined coverage") found 550
lines the covering array reaches that the default configuration alone does not,
**mostly in `lib/md5.c` (150 lines) and `lib/curl_sha512_256.c` (87 lines)** — and
notes, without yet checking the source, "these look like curl's own hash code,
probably only used when curl is built without OpenSSL." If that holds up (Task
B's job to confirm, by finding the `#ifdef`/`CURL_DISABLE_*` or
`USE_OPENSSL`-style guard in curl's source around those lines), the template above
would be filled in roughly like this:

- `{target_file}` / `{target_lines}`: `lib/md5.c`, the uncovered lines from the
  covering-array-vs-default diff.
- `{interaction_description}`: "curl's own MD5 implementation in `lib/md5.c` is
  compiled in and used only when `tls` is not OpenSSL (or more precisely, whichever
  macro the source actually checks — confirm before handing this to the LLM); with
  `tls: openssl`, curl calls OpenSSL's MD5 instead, so `lib/md5.c` is present in the
  binary but its code never runs."
- `{config_yaml}`: a full configuration with `tls: none` (one already exists,
  `models/configs/full/no-tls.yaml`, plus explicit values for the other 21
  options).

This is an illustration of how to fill in the template once a target is confirmed,
not a confirmed target itself — Task B still has to verify the actual guard in the
source and name the precise lines before this (or any other candidate) goes to the
LLM for real.

# Our project so far, step by step

ENS 491: Agentic AI for Detecting and Testing Configuration Option Interactions

Safiye Nur Narman, Fethiye Ebrar Güçlü, Rana Keleş. 28 December 2026. Step 11 was added on
2 January 2027.

This page tells what we did from the beginning until now, in order. After the 16 December
demo, our advisor's questions made us check our work again, and we found mistakes. Each
mistake is explained in the step where we made it, in a box like this:

> **What we got wrong:** what the mistake is, why we made it, and how we want to fix it.

| Step | What we did | Did we find a mistake? |
|---|---|---|
| 1 | Chose the question and the program (curl) | no |
| 2 | Listed curl's options and rules (the model) | **yes**: some rules are missing |
| 3 | Built, tested and measured 8 configurations | no |
| 4 | Looked at what curl's own tests check | no |
| 5 | Wrote 4 tests with AI | **yes**: they check less than we said |
| 6 | Generated 10 configurations (2-way covering array) | **yes**: our biggest mistake |
| 7 | Ran the 10 configurations | no, but we did not explain the result well |
| 8 | Generated 27 configurations (3-way) and measured the four coverage statistics | **yes**: the percentages were not comparable |
| 9 | Found an overlooked interaction and wrote a fifth test | **yes**: the test is too narrow |
| 10 | Where we were on 28 December, and our plan | |
| 11 | What we corrected after the meeting (2 January 2027) | |

---

## Step 1. The question and the program

**Our question:** a program can be built with many options. Do some options cause
problems when they are used together? Do the existing tests notice it? If not, can an AI
write the tests that would?

**The program:** we chose curl, version 8.17.0. It transfers data over the network. We
chose it for three reasons:

- it is open source and has many build options,
- it comes with its own test suite of about 1,890 tests,
- its tests say which features they need. If a feature is missing, the test is
  **skipped**: it does not run, so it neither passes nor fails.

**Words we use:**

| Word | Meaning |
|---|---|
| Option | Something that can be on or off when curl is built, for example `http` |
| Configuration | One full list of choices: every option is on or off |
| Build | The curl program made from one configuration |
| Default | curl built without changing anything. All 22 options we study are on |

Details: [why we chose curl](selection.md)

---

## Step 2. The model: 22 options and 6 rules

We wrote down 22 build options of curl and the rules between them. This list is our
**model** ([models/curl.yaml](../models/curl.yaml)).

- 11 protocols: `http`, `ftp`, `smtp`, `imap`, `pop3`, `telnet`, `tftp`, `dict`, `mqtt`,
  `ldap`, `ldaps`
- 9 features: `proxy`, `cookies`, `http-auth`, `mime`, `form-api`, `alt-svc`, `hsts`,
  `ipv6`, `verbose`
- 2 libraries: `tls`, `zlib`

The 6 rules:

| Rule | If we break it |
|---|---|
| `ldaps` needs `ldap` | silent |
| `hsts` needs `tls` | silent |
| `hsts` needs `http` | silent |
| `alt-svc` needs `http` | silent |
| `form-api` needs `mime` | error if we ask for `form-api`, silent if we do not mention it |
| we must choose a TLS library, or say that we want none | error |

- **Error:** the build stops and we see a message.
- **Silent:** the build continues, but curl leaves the feature out and we may not notice.
  We call this a **silent constraint**. It is the most interesting case for our project.

We confirmed each rule by really running curl's build script.

> **What we got wrong: the model is not complete.**
>
> These options also need something, and they are also turned off silently:
>
> | Option | Needs | Where it is written |
> |---|---|---|
> | `cookies` | `http` | `lib/curl_setup.h`, lines 287-298 |
> | `http-auth` | `http` | the same lines |
> | `form-api` | `http` too, not only `mime` | the same lines |
> | `mime` | at least one of `http`, `smtp`, `imap` | `lib/mime.h`, line 136 |
>
> **Why:** we looked for rules only in the build script (`configure.ac`). These rules are
> inside curl's own code.
>
> **How to fix it:** add these rules, and search the rest of curl's code for others.
> There may be more that we have not found yet.

---

## Step 3. Build, test, measure

We wrote a script, [run_config.sh](../scripts/run_config.sh). We give it one
configuration and it:

1. builds curl with those options,
2. runs curl's tests,
3. measures **coverage**: how much of curl's code ran during the tests.

| Coverage | Question |
|---|---|
| Line | Which lines ran? |
| Function | Which functions were called at least once? |
| Branch | For each decision (`if`), were both the yes and the no side taken? |

First we ran 8 configurations that we picked by hand: the default, and 7 with one or a
few options off. For example:

| Configuration | Tests that passed | Tests skipped | Lines covered |
|---|---|---|---|
| default | 1,601 | 287 | 37,186 of 55,069 |
| `ftp` off | 1,328 | 560 | 33,366 of 52,142 |
| `http` off | 637 | 1,253 | 24,937 of 42,413 |

**What we learned:** when an option is off, two things happen. Its code is not in the
program, so the total gets smaller. The tests that need it are skipped, so fewer lines
run. This explains many of the later numbers.

Details: [coverage of every configuration](../results/coverage_table.md)

---

## Step 4. What curl's own tests check

We asked: do any of curl's 1,890 tests check our 6 rules? The answer is **no**.

A curl test runs on one finished build. It can ask "is this feature here?", and skip
itself if it is not. It cannot ask "did somebody want this feature, and did the build
silently leave it out?"

Details: [analysis of the existing tests](../tests/existing/stage2-analysis.md)

---

## Step 5. Four tests written with AI

We wrote 4 tests with the help of AI, one for each rule that is always silent. We copied
the expected results from real runs.

| Test | Runs only on builds without | What it does | Expected answer |
|---|---|---|---|
| test9001 | `ldap` | uses an `ldaps://` address | "Protocol "ldaps" not supported" |
| test9002 | `tls` | uses `--hsts` | "the installed libcurl version does not support this" |
| test9003 | `http` | uses `--hsts` | the same message |
| test9004 | `http` | uses `--alt-svc` | the same message |

On the 3 configurations where we first tried them, they added 4, 10 and 21 lines.

> **What we got wrong: the tests check less than we said.**
>
> We said that these tests check the silent constraints. In fact they check **what curl
> says when a feature is missing**. They do not check that we asked for the feature and
> curl silently left it out.
>
> For example, test9001 runs on every build without `ldap`, even if nobody asked for
> `ldaps`.
>
> **Why:** as we saw in step 4, a curl test only sees the finished build. We used the
> same kind of test, so it has the same limit.
>
> **How to fix it:** compare what we asked for with what is in the build. This has to be
> done outside curl's test suite, by our own script.

Details: [the generated tests](../tests/generated/README.md)

---

## Step 6. Ten configurations: the 2-way covering array

22 options give about **4.2 million** configurations. One takes about 5 minutes, so all
of them would take about 40 years. We needed a small, well-chosen set.

A **2-way covering array** is a small set of configurations in which every **pair** of
option values appears at least once. A small example with 3 options:

| | A | B | C |
|---|---|---|---|
| 1 | off | off | off |
| 2 | off | on | on |
| 3 | on | off | on |
| 4 | on | on | off |

Every pair is here (for example "A on, B on" is in row 4). The triple "A on, B on, C on"
is not. A 2-way array does not promise triples.

We used PICT, a free tool from Microsoft. It gave us **10 configurations** that contain
all 923 pairs. (22 options give 231 pairs of options, each with 4 combinations: 924. One
is not allowed, `form-api` on with `mime` off, because that build stops.)

> **What we got wrong: we did not really test every pair. This was our biggest mistake.**
>
> We told PICT only the rule that stops the build. We did not tell it the silent rules.
> So PICT wrote configurations such as `ca-02`:
>
> | Option | What we asked for | What was in the build |
> |---|---|---|
> | `http` | off | off |
> | `hsts` | **on** | **off** |
>
> curl silently left `hsts` out. But we counted every pair with "`hsts` on" in this
> configuration as tested. This is known as a **masking effect**: one problem hides other
> combinations ([Yilmaz et al., 2014](https://research.sabanciuniv.edu/id/eprint/25189/)).
>
> We asked for `hsts` in 5 of the 10 configurations. It was really there in only **1**.
>
> **How big the problem is:**
>
> | The 923 pairs in our list | |
> |---|---|
> | Really tested | 876 |
> | Possible, but **never tested** | **40** |
> | Impossible, because a silent rule does not allow them | 7 |
>
> All 10 configurations built without an error, but only **3 of 10** contained everything
> we asked for.
>
> **Why we did it:** we left the silent rules out on purpose, because we wanted to see
> what curl does when they are broken. That idea was reasonable. The mistake was to use
> the same 10 configurations for two goals: testing every pair, and breaking the rules.
>
> **Why we did not notice:** our check read the configuration files, not the finished
> builds. In the files, every pair is there.
>
> **How to fix it:** give all the rules to PICT and generate the array again. Break the
> silent rules in a few separate configurations. Check the finished builds too.

Details: [how the arrays were made](../models/covering-array/README.md)

---

## Step 7. Running the 10 configurations

We ran curl's own tests on all 10 and combined the results. A line counts as covered if
at least one of the 10 configurations covered it. This is **cumulative** coverage.

| | Lines covered |
|---|---|
| default (1 build) | 37,186 |
| 2-way array (10 builds together) | 36,441 |

### Why do 10 builds cover fewer lines than 1?

This looks wrong, but it is correct. We did not explain it well at the demo.

- In the default everything is on. In our 10 configurations about half of the options are
  off, so many tests are skipped. One of them (`ca-08`) runs only 170 tests.
- Some code needs **three** options on together. Many tests for logging in with a
  password need `http`, `http-auth` and `tls`. **None of the 10 configurations has all
  three on.**

The numbers add up:

| | Lines |
|---|---|
| Covered by the default | 37,186 |
| Covered by the default, but not by the 10 configurations | − 1,295 |
| Covered by the 10 configurations, but not by the default | + 550 |
| **Covered by the 10 configurations** | **36,441** |

About half of the 1,295 lines (689) are in curl's authentication code.

### What we found: login tests fail when `http-auth` is off

With `http` on and `http-auth` off, many of curl's own tests fail: 78, 97 and 37 in the
three configurations of this kind. In all the others, at most 3 fail. Most of the failing
tests log in with a password but do not say that they need `http-auth`. So they run and
fail instead of being skipped. None of our 8 hand-picked configurations could show this.

### How much do the numbers move by themselves?

We ran one configuration twice without changing anything. The number of covered lines
changed by 2, so a very small gain can be chance. For this reason we ran our new tests
alone when we measured what they add.

### The four AI tests on these configurations

They ran 20 times and passed 20 times, and added 7 lines. The rule was really broken in
only 6 of the 20 runs. (We first wrote 22 runs. This was a counting mistake.)

Details: [results of the 10 configurations](../results/d10-results.md),
[results of the four tests](../results/task-a-results.md)

---

## Step 8. The 3-way array and the four coverage statistics

Our advisor asked for four statistics: the existing tests, and the existing tests with
our new tests, on the default and on the 2-way and 3-way covering arrays.

For this we generated a **3-way** array: every **triple** of option values appears at
least once. It has **27 configurations**. The runs took about 2 hours.

### Results

| Tests | Configurations | Lines covered | Percentage (common total) |
|---|---|---|---|
| 1. existing | default | 37,186 | **66.33%** |
| 2. existing + new | default | 37,186 | 66.33% |
| 3. existing | 2-way | 36,441 | **65.00%** |
| 4. existing + new | 2-way | 36,452 | 65.02% |
| 3. existing | 3-way | 37,774 | **67.38%** |
| 4. existing + new | 3-way | 37,783 | 67.40% |

"New" means our 5 new tests: the four of step 5 and the fifth of step 9. The common total
is 56,061 lines: all lines compiled in at least one of our builds.

**What the results say:**

- **3-way covers the most.** It covers every line the default covers, plus 588 more. 540
  of these 588 lines are not compiled in the default build at all.
- **3-way fixes the problem of step 7.** Four of the 27 configurations have `http`,
  `http-auth` and `tls` on together.
- **Our new tests add almost nothing:** 0 lines on the default, 11 on 2-way and 9 on
  3-way. On the default they are all skipped, because each one needs a feature to be off.
  On the others they only check a short error message.
- **The login problem appears again:** all 7 configurations of the 3-way array with `http`
  on and `http-auth` off have 37 to 99 failing tests.

> **What we got wrong: our percentages could not be compared.**
>
> At the demo we showed 67.53% (default), 65.10% (2-way) and 67.38% (3-way). So the 3-way
> array covered **more** lines than the default but had a **lower** percentage.
>
> **Why:** each percentage had a different total, because each build compiles different
> code. It is like comparing 7 correct answers out of 10 with 13 out of 20: the second
> has more correct answers but a lower percentage.
>
> | | Lines covered | Total we used | Percentage we showed | With one common total |
> |---|---|---|---|---|
> | default | 37,186 | 55,069 | 67.53% | 66.33% |
> | 2-way | 36,441 | 55,980 | 65.10% | 65.00% |
> | 3-way | 37,774 | 56,061 | 67.38% | 67.38% |
>
> The measurements were correct. The comparison was not.
>
> **How to fix it:** always use one common total, as in the table above.

> **The mistake of step 6 is also here.** We gave PICT the same incomplete rules. Only 11
> of the 27 configurations contained everything we asked for.
>
> | The 12,280 triples in our list | |
> |---|---|
> | Really tested | 11,402 |
> | Possible, but **never tested** | **610** |
> | Impossible, because a silent rule does not allow them | 268 |
>
> The coverage numbers are still correct for the configurations we ran, because we
> measured them on the real builds. When we generate the arrays again, the 2-way and
> 3-way numbers will change.

Details, with function and branch coverage:
[coverage statistics](../results/coverage-statistics.md)

---

## Step 9. An overlooked interaction, and a fifth test

### What we found

If curl is built without `mime` and we try to send a form (`curl --form`), it stops with:

    curl: (27) Out of memory

Memory is not the problem. The feature is simply not in the build. The message misleads
the user, and none of curl's own tests check this case.

### The test

We wrote **test9005** for it with AI. From now on we keep an AI-written test only if:

1. it passes on a real build,
2. it is skipped where it does not apply,
3. it really runs the uncovered code it was written for.

> **What we got wrong: the test is too narrow.**
>
> - We ran it on all 38 configurations. It ran on 16 builds: 9 passed and **7 failed**.
> - In those 7 builds `verbose` is off too. Then curl prints only "Error", but our test
>   expects "Out of memory". This is a mistake in our test, not in curl.
> - It is also skipped in 3 builds where it should run. There `mime` was asked for, but it
>   was silently left out (one of the rules missing in step 2). curl's test tool still
>   says that `mime` is there.
>
> **Why:** before adding the test, we tried it only on builds with `verbose` on.
>
> **How to fix it:** make the test run only when `verbose` is on, and try every new test
> on more configurations before we keep it.

Details: [the interaction](overlooked-interactions.md),
[how we choose tests](coverage-criterion.md)

---

## Step 10. Where we were on 28 December

Step 11 tells what we did after the meeting.

### What we can say with confidence

- Every silent rule in our model really happens in curl.
- curl's own tests do not check these rules.
- `http` on with `http-auth` off makes 37 to 99 of curl's own tests fail, in all 10
  configurations where we have it (3 in 2-way, 7 in 3-way).
- `curl --form` gives a misleading message when `mime` is missing.
- The coverage numbers are correct for the configurations we ran.

### What we cannot say yet

- That we tested every pair or every triple.
- That we know all of curl's silent rules.
- That tests written with AI can raise coverage. The 5 tests so far do not show this.

### Our plan

None of this has been done yet. We would like to agree on it with our advisor first.

1. **Complete the model** with the missing silent rules.
2. **Generate both arrays again**, with all the rules given to PICT.
3. **Check every build:** is everything we asked for really there?
4. **Break the silent rules separately**, in a few extra configurations.
5. **Run everything again** and report coverage with one common total.
6. **Fix test9005**, then use AI to write tests for code that no test covers yet.
7. **Evaluate the results and write the final report.**

### Questions for our advisor

1. Is it right to separate the two goals, testing every pair and breaking the silent
   rules, into two sets of configurations?
2. Many tests are skipped because of the configuration. Should a pair still count as
   tested if the tests that need it were skipped? We think this is related to
   [test case-aware covering arrays](https://research.sabanciuniv.edu/id/eprint/19352).
3. Should we keep both the 2-way and the 3-way array?
4. When should we stop asking the AI for new tests?

---

## Step 11. What we corrected after the meeting

- **The model is complete for the silent rules we can search for.** It has 10 rules now. A
  script compiled curl for every two options and found no other rule.
- **Both arrays were made again with all the rules:** 10 configurations for 2-way, 30 for
  3-way.
- **Every build is checked.** All 40 contain everything we asked for. All 916 possible pairs
  and all 12,012 possible triples were really built.
- **The silent rules are broken separately**, in 8 extra configurations.
- **test9005 is corrected.** It runs only where `verbose` is on.
- **Coverage is calculated as our advisor showed us:** the lines that ran in at least one
  build, divided by the lines compiled in at least one build. This is used instead of the
  "common total" of step 8.

| Tests | Configurations | Lines covered | Line coverage | Branch coverage |
|---|---|---|---|---|
| existing | default | 37,193 | 67.54% | 46.51% |
| existing + new | default | 37,193 | 67.54% | 46.51% |
| existing | 2-way | 37,646 | 67.22% | 48.85% |
| existing + new | 2-way | 37,655 | 67.24% | 48.87% |
| existing | 3-way | 37,684 | 67.22% | 50.83% |
| existing + new | 3-way | 37,693 | 67.24% | 50.85% |

**Still to do:** use AI to write tests for code that no test covers yet. The new tests still
add only 9 lines.

Details: [coverage statistics](../results/coverage-statistics.md),
[how the arrays were made](../models/covering-array/README.md)

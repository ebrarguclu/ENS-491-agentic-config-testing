# Plan for D9 to D13

After the third meeting with our advisor, the next part of the project becomes more
systematic. Until D8 we picked configurations by hand and wrote a few targeted tests.
From now on:

1. the configurations to test are chosen by a **covering array** instead of by hand,
2. coverage is measured per run **and** for all runs together, including **branch
   coverage**,
3. the AI writes tests in a **loop**: find code that is still not covered, ask for tests,
   run them, measure again, and stop when a stopping rule says so. Every round is logged.

If a term is unfamiliar, see [Key terms](../README.md#key-terms).

## Phase 0: clean-up before starting (done)

Before D9 we fixed what was left over from D1 to D8, so that the new work starts from
correct documents:

- The D8 demo script showed the wrong `configure` output for the LDAPS step. It now shows
  the real output, and it explains how to build on macOS with OpenSSL 3.
- Different files described the silent rules in different ways ("5 of 6", "4 of 6").
  They now all say the same thing: C1, C3, C4 and C5 are always silent, C6 is silent only
  when the form API is left at its default, and C2 is always an error.
- The Stage 2 analysis now describes the existing tests for C1, C5 and C6 correctly.
- The READMEs now show D1 to D8 as done and list D9 to D13.

## Who does what

| # | Deliverable | Main tasks | Owner | Needs first |
|---|---|---|---|---|
| D9 | Full configurations and a covering array | Full-configuration rule, `auto` options made explicit, LDAP and zlib requirements in the model (done, Safiye). Write the model as input for a CIT tool, generate a 2-way covering array and turn every row into a full configuration file (done, Ebrar). Full equivalents of the 8 D6 configurations, and a check in `config_tools.py` that rejects a configuration that is not full (done, Ebrar) | Safiye Nur Narman, Fethiye Ebrar Güçlü | nothing |
| D10 | Running and measuring | Add branch coverage to the run script. Run every configuration of the covering array. Combine the coverage of all runs into one number. Run one configuration twice to see how much the numbers change between identical runs | Rana Keleş | D9 (the branch coverage part can start now, with the D6 configurations) |
| D11 | The AI test-writing loop | List the branches that are still not covered after D10. Ask the AI for curl tests aimed at them. Run the tests and keep the ones that work. Measure again. Stop when the stopping rule is met or a round adds nothing new. Log every round: what was asked, what came back, what was kept, and the coverage before and after | Fethiye Ebrar Güçlü, Safiye Nur Narman | D10 |
| D12 | Evaluation | Coverage gained per round, compared with the covering array alone. How many AI-written tests worked. Which gains are larger than the run-to-run difference measured in D10 | Rana Keleş | D11 |
| D13 | Final report and presentation | Write up D1 to D12 and prepare the presentation | All, led by Fethiye Ebrar Güçlü | D12 |

## Decisions made while building the covering array (D9)

- **Which CIT tool: PICT, not ACTS.** ACTS with constraint support has to be requested
  from NIST by email and waited for; PICT is open source, supports the same constraints,
  and was already usable the same day (built from
  [microsoft/pict](https://github.com/microsoft/pict)). We used PICT and did not wait on
  an ACTS request.
- **`ldap` on Linux: installed the library.** We installed `libldap-dev` instead of
  forbidding `ldap: enabled` on Linux. Confirmed with `./configure --enable-ldap`:
  `LDAP: enabled (OpenLDAP)`. Both values of `ldap` are now buildable on this machine, so
  the covering array did not need to treat it as a forbidden value.
- **The covering array does not avoid our silent constraints.** Only the two error-type
  rules (C2, C6) were turned into PICT exclusion constraints. C1, C3, C4 and C5 were left
  free, and 6 of the resulting 10 rows do hit one of them. See
  [models/covering-array/README.md](../models/covering-array/README.md) for the full
  method and the verification that every required option-value pair is actually covered.
- **Full equivalents of the 8 D6 configurations, and `config_tools.py check-full`.**
  These two items did not have a clear owner yet. Ebrar took them, since her share of D9
  to D13 was the lightest of the three of us. See
  [models/configs/full/README.md](../models/configs/full/README.md) for what was built
  and how it was checked, including a real build of two of the eight.

## Decisions made for the D11 coverage criterion (Task C, 9 December meeting)

- **"One test per modeled constraint" is not the D11 criterion.** [Task
  A](../results/task-a-results.md) ran the D7 tests (one per always-silent
  constraint) on all 10 covering-array configurations: they pass exactly where
  expected, but add only 0-7 lines per configuration (+7 combined). They were aimed
  at constraints, not at uncovered code, so D11 has to start from uncovered code
  instead. The coverage criterion, the keep/reject rules for a generated test, and
  the prompt template to hand the LLM are in
  [docs/coverage-criterion.md](coverage-criterion.md).

## Task B: the D11 target (16 December)

[docs/overlooked-interactions.md](overlooked-interactions.md) names D11's first
target: C6's silent case (`--disable-mime` alone silently drops `form-api` too,
and `curl --form` then fails with a misleading "Out of memory" instead of a
clean "not built in" message). It also found that no interaction from our 6
constraints can show a gain under `default` specifically, since `default` keeps
every modeled option at its enabled default — worth saying to the advisor
directly rather than treating it as unfinished work.

## Decisions we still have to make

- **The stopping rule for D11.** For example: stop after a fixed number of rounds, or
  when one round adds less coverage than the run-to-run difference from D10.

## Questions for our advisor

- Is 2-way (pairwise) strength enough, or should we also try 3-way?
- Should the covering array contain combinations that break silent constraints on
  purpose?
- Is branch coverage, for each run and for all runs together, the right main measure
  for D10 to D12?

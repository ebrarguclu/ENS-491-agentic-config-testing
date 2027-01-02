# 2-way and 3-way covering arrays for curl

**The arrays we use now** were made in January 2027, with all 10 rules of the model:

| Array | Configurations | PICT output | Seed | Possible combinations, all built |
|---|---|---|---|---|
| 2-way | 10, [models/configs/valid-2way/](../configs/valid-2way/) | [pict-output-all-rules-2way.tsv](pict-output-all-rules-2way.tsv) | 301 | 916 pairs |
| 3-way | 30, [models/configs/valid-3way/](../configs/valid-3way/) | [pict-output-all-rules-3way.tsv](pict-output-all-rules-3way.tsv) | 1007 | 12,012 triples |

## Why we made them again

The first arrays (the second half of this page) were given only the rule that stops the
build. PICT did not know the silent rules, so it wrote configurations such as "`http` off,
`hsts` on". curl built them without `hsts`, and we still counted `hsts` as tested. 40
possible pairs and 610 possible triples were never really built.

Now there are two separate sets:

- **The covering arrays** respect every rule, so everything that is asked for is built.
- **[models/configs/silent-rules/](../configs/silent-rules/)** has 8 configurations. Each
  one breaks one silent rule on purpose and keeps everything else as close to the default
  as possible.

## How they were made

```sh
# model -> PICT input (22 options, 9 rules; the TLS choice needs no rule in PICT)
python3 scripts/covering_array.py model-to-pict models/curl.yaml models/covering-array/curl-all-rules.pict.txt

pict models/covering-array/curl-all-rules.pict.txt /r:301       > models/covering-array/pict-output-all-rules-2way.tsv
pict models/covering-array/curl-all-rules.pict.txt /o:3 /r:1007 > models/covering-array/pict-output-all-rules-3way.tsv

python3 scripts/covering_array.py rows-to-configs models/curl.yaml \
  models/covering-array/pict-output-all-rules-2way.tsv models/configs/valid-2way --prefix valid2
python3 scripts/covering_array.py rows-to-configs models/curl.yaml \
  models/covering-array/pict-output-all-rules-3way.tsv models/configs/valid-3way --prefix valid3
```

**Choosing the seed:** PICT gives arrays of different sizes for different seeds. We tried
5,000 seeds and kept the array with the fewest configurations, and the lowest seed if there
was a tie. We decided this before looking at any coverage.

## How they were checked

`verify` finds the possible combinations from the model, without using PICT. With
`--built results` it reads what was **really built**, not the configuration files:

```
$ python3 scripts/covering_array.py verify models/curl.yaml models/configs/valid-2way --built results
924 pairs in total, 8 impossible because of the constraints, 916 possible.
All 916 possible pairs are in the finished builds.

$ python3 scripts/covering_array.py verify models/curl.yaml models/configs/valid-3way --strength 3 --built results
12320 3-way combinations in total, 308 impossible because of the constraints, 12012 possible.
All 12012 possible 3-way combinations are in the finished builds.
```

---

# The first arrays (November and December 2026, not used any more)

Everything below describes the first arrays. We keep it because the earlier results were
made with them. The commands below now give the new arrays, because the model has changed.
To check the first arrays as we did then, add `--rules error` to `verify`.

10 full configurations ([models/configs/covering-array/](../configs/covering-array/))
generated so that every pair of option values in [models/curl.yaml](../curl.yaml)
appears together in at least one of them, instead of the 8 hand-picked
configurations used up to D7/D8.

## Tool choice: PICT, not ACTS

[docs/plan-d9-d13.md](../../docs/plan-d9-d13.md) left "which CIT tool" open: NIST
ACTS or Microsoft PICT. The constraint-aware version of ACTS has to be requested
from NIST by email and waited for; PICT is open source, builds from source in
under a minute, and already supports the `IF ... THEN ...` constraints we need.
We used PICT and did not wait on an ACTS request. (If ACTS is still wanted later
for comparison, the request to NIST is a separate, manual step — nothing here
depends on it.)

PICT (v3.7.4) was built from [microsoft/pict](https://github.com/microsoft/pict)
with `cmake -B build -DCMAKE_BUILD_TYPE=Release . && cmake --build build`. It is a
build tool here, like `lcov`, not part of curl or of this repository.

## `ldap` on Linux: installed the library, did not forbid the value

The other open decision was what to do about `ldap: enabled` on a Linux machine
with no LDAP development libraries (environment requirement R1). We installed
`libldap-dev` (`apt-get install libldap-dev`) instead of forbidding the value.
Confirmed on this machine:

```sh
./configure --without-libpsl --with-openssl --enable-ldap ...
# checking whether to support ldap... yes
# LDAP: enabled (OpenLDAP)
```

This means `ldap` could be treated as a free parameter in the covering array,
the same as any other option, and both of its values are now actually buildable
here — which matters, because forbidding `ldap: enabled` would have also made it
impossible to generate rows that combine `ldap: enabled` with other options.

## Silent constraints were not excluded

The covering array must not avoid the four silent constraints (C1, C3, C4, C5):
they are what this project studies, so a covering array that steers around them
would hide exactly the interactions we want in the test set. Only the two
**error**-type rules were turned into PICT exclusion constraints, because a
combination that violates one of them does not build at all and only wastes a
run:

- **C6** (`form-api` requires `mime`, error when `form-api` is requested
  explicitly): `IF [form-api] = "enabled" THEN [mime] = "enabled";`
- **C2** (a TLS backend is mandatory) needed no PICT constraint: `tls` has only
  its two real values (`openssl`, `none`) as a PICT parameter, so PICT always
  assigns one; there is no "unset" value to exclude.

C1, C3, C4 and C5 were left completely unconstrained in the PICT model. The
result: 6 of the 10 generated rows hit one of them --

| Row | Silent constraint hit | Why |
|---|---|---|
| ca-01 | C1 | `ldaps: enabled`, `ldap: disabled` |
| ca-02 | C4 | `hsts: enabled`, `http: disabled` |
| ca-05 | C4 | `hsts: enabled`, `http: disabled` |
| ca-06 | C3 | `hsts: enabled`, `tls: none` |
| ca-08 | C5 | `alt-svc: enabled`, `http: disabled` |
| ca-10 | C4 | `hsts: enabled`, `http: disabled` |

ca-02's configure output was checked by hand to confirm this is real, not just a
property of the YAML: `checking whether to support HSTS... yes`, yet the final
summary says `HSTS: no` -- the same misleading-message pattern already recorded
for C4 in [models/curl.yaml](../curl.yaml), now reproduced in a covering-array row
rather than a hand-picked one.

## How the 10 rows were produced

```sh
# model -> PICT input (22 parameters, 1 constraint from the 2 error-type rules)
python3 scripts/covering_array.py model-to-pict models/curl.yaml models/covering-array/curl.pict.txt

# PICT -> one row per test case (tab-separated)
pict models/covering-array/curl.pict.txt > models/covering-array/pict-output.tsv

# each row -> a full configuration YAML, same format as models/configs/*.yaml
python3 scripts/covering_array.py rows-to-configs models/curl.yaml \
  models/covering-array/pict-output.tsv models/configs/covering-array --prefix ca
```

[scripts/covering_array.py](../../scripts/covering_array.py) has the full
reasoning in its module docstring.

## Verification

Per the project's rule (nothing is accepted before it is checked with a tool),
the array was not just trusted to be correct because PICT produced it:
`python3 scripts/covering_array.py verify models/curl.yaml models/configs/covering-array`
independently re-derives, from the model alone, every pair of option values that
is allowed to appear together, and checks each one is present in at least one of
the 10 configurations -- without relying on PICT's own accounting.

```
10 of 10 configuration(s) are full and respect every error-type constraint.
All 923 required option-value pairs are covered by at least one configuration.
```

923 matches by hand: 22 options give C(22,2) = 231 pairs of options; almost all
pairs have 2 values each, so 2x2 = 4 value-combinations per pair, 231 x 4 = 924,
minus the 1 combination C6 forbids (`form-api: enabled` with `mime: disabled`) =
923.

## What this hands to D10

[models/configs/covering-array/ca-01.yaml](../configs/covering-array/ca-01.yaml) through
`ca-10.yaml` are ordinary full configurations in the same format
`scripts/run_config.sh` already reads (see "Full configurations" in
[models/schema.md](../schema.md)) -- nothing about the run script needs to change
to build and test them. Building and measuring branch coverage for all 10,
and combining the coverage of all runs into one number, is D10 (Rana Keleş).

## 3-way covering array

Our advisor asked for the coverage statistics on both a 2-way and a 3-way covering
array. The 3-way array has **27 full configurations**
([models/configs/covering-array-3way/](../configs/covering-array-3way/), `ca3-01` to
`ca3-27`): every combination of three option values that is allowed appears together
in at least one of them.

It uses the same PICT model as the 2-way array ([curl.pict.txt](curl.pict.txt)), with
the same single exclusion constraint for C6. Only the strength changes:

```sh
# PICT -> one row per test case, strength 3
pict models/covering-array/curl.pict.txt /o:3 > models/covering-array/pict-output-3way.tsv

# each row -> a full configuration YAML
python3 scripts/covering_array.py rows-to-configs models/curl.yaml \
  models/covering-array/pict-output-3way.tsv models/configs/covering-array-3way --prefix ca3
```

PICT v3.7.4 was built on macOS from the same source as above, with `make` (CMake is not
needed). PICT's output depends on the platform: on macOS the 2-way command above gives
12 rows instead of the 10 it gave on Linux, although both cover all 923 pairs. This is
why the PICT output files are kept in this folder, and the configurations are made from
them, not from a new PICT run. We tried 200 random seeds (`/r:<seed>`) for the 3-way
array and none gave fewer than 27 rows, so we kept PICT's default output.

### Verification

`verify` now takes `--strength 3`, which checks every combination of three option
values in the same way, without relying on PICT:

```
$ python3 scripts/covering_array.py verify models/curl.yaml models/configs/covering-array-3way --strength 3
27 of 27 configuration(s) are full and respect every error-type constraint.
All 12280 required option-value 3-way combinations are covered by at least one configuration.
```

12280 matches by hand: C(22,3) = 1540 triples of options, 2 x 2 x 2 = 8 value
combinations each, 1540 x 8 = 12320, minus the 40 combinations that contain
`form-api: enabled` with `mime: disabled` (20 other options x 2 values) = 12280. PICT
reports the same number. The same 27 configurations also pass the 2-way check, and the
2-way array fails the 3-way check (2300 of 12280 combinations missing), so the check
really tests something.

As in the 2-way array, the silent constraints were not excluded: 15 of the 27 rows hit
at least one of C1, C3, C4 or C5.

### Runs

The configurations of the "only the new tests" runs, which differ only in their name,
are in
[models/configs/covering-array-3way-only-generated/](../configs/covering-array-3way-only-generated/).

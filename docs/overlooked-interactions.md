# Overlooked interactions (Task B)

Main question for this task: *of the 6 constraints in
[models/curl.yaml](../models/curl.yaml), which ones are still not checked by
**any** test anywhere — not by curl's own ~1,890 tests, and not by our own D7
tests (`tests/generated/`) — and are therefore the best candidates for D11's
first round of AI-generated tests?*

## Starting point

[tests/existing/stage2-analysis.md](../tests/existing/stage2-analysis.md) (Stage 2)
already established that curl's own test suite checks none of the 6 constraints
as cross-build interactions. [tests/generated/README.md](../tests/generated/README.md)
(D7) closed that gap for 4 of the 6 — C1, C3, C4, C5 — with `test9001`-`test9004`,
and explicitly flagged the other two as open, in its "Not covered here: C2 and C6"
section:

| Constraint | Covered by D7? | Why / why not |
|---|---|---|
| C1 `ldaps` requires `ldap` | Yes (`test9001`) | |
| C2 a TLS backend is required | **No** | Always a `configure`-time error, before any binary exists — needs a different kind of test (checks `configure`'s exit code/output, not a curl-level test) |
| C3 `hsts` requires `tls` | Yes (`test9002`) | |
| C4 `hsts` requires `http` | Yes (`test9003`) | |
| C5 `alt-svc` requires `http` | Yes (`test9004`) | |
| C6 `form-api` requires `mime` | **Partially** — only the explicit-request error case | The *silent* case (`--disable-mime` alone, `form-api` left at its default) was flagged by D7 as "a reasonable next step" but never written |

So two constraints are still open. This task's job is to decide which of them is
the real target for D11.

## What we found: the overlooked interaction is C6's silent case

**`--disable-mime` alone — without asking for `form-api` explicitly — silently
drops the form API, and a program that then tries to use it gets a misleading
"out of memory" error instead of curl's normal "this build doesn't support that"
message.** This is new: it was not in the repo anywhere before this check (verified
with `grep -rn "Out of memory\|CURLE_OUT_OF_MEMORY" docs/ tests/ results/`, no hits).

### Step 1 — confirm the silent `configure` behavior (already noted in the model)

[models/curl.yaml](../models/curl.yaml) (lines 336-341) already records that
`configure --disable-mime` alone exits 0 and silently disables `form-api` too
("checking whether to support the form API... no"), while asking for
`--enable-form-api` explicitly on top of `--disable-mime` is a hard `configure`
error. We re-ran this ourselves to be sure, on `curl-8_17_0`:

```sh
./configure --without-ssl --without-libpsl --disable-mime
# ...
# checking whether to support the MIME API... no
# checking whether to support the form API... no
# (exit 0 — no error, no warning)
```

`lib/curl_config.h` confirms both `CURL_DISABLE_MIME` and `CURL_DISABLE_FORM_API`
get set, from this one flag.

### Step 2 — find out what actually happens at runtime (the new part)

Nothing in the repo had checked what a real `curl` command does on a build like
this. We built it (`make -C lib && make -C src`) and ran `--form`, which is the
CLI's normal way to invoke the form/MIME API:

```sh
$ ./src/curl --form "field=@/tmp/dummy.txt" http://example.com/
curl: (27) Out of memory
$ echo $?
27
```

`-v` shows this happens before any network connection is attempted — it's a pure
build-configuration effect, not a networking error.

### Why this is a real, previously-overlooked finding

Reading `lib/mime.c` and `src/tool_formparse.c` explains why the error is
*misleading* rather than clean, which is what makes this interesting enough for
D11, not just another skip:

- For C1/C3/C4/C5 (D7's 4 tests), the CLI's flag table itself checks the feature
  and returns `PARAM_LIBCURL_DOESNT_SUPPORT` — the clean, generic "this build does
  not have the feature this flag needs" message test9001-9004 rely on.
- `--form` has no such check in `src/tool_getparam.c` or `src/tool_formparse.c`.
  When `CURL_DISABLE_MIME` is set, `lib/mime.c` instead compiles **stub**
  versions of `curl_mime_init()` etc. that return `NULL` / `CURLE_NOT_BUILT_IN`
  (`lib/mime.c:2221` on, "Mime not compiled in: define stubs for externally-
  referenced functions"). `tool_formparse.c`'s `tool2curlmime()` treats a `NULL`
  return from `curl_mime_init()` as `CURLE_OUT_OF_MEMORY` (`src/tool_formparse.c`,
  `if(!*mime) ret = CURLE_OUT_OF_MEMORY;`) — because that is normally the only
  reason `curl_mime_init` would fail. It has no way to tell "out of memory" apart
  from "mime isn't built in," so the user gets the wrong error code and message
  for a build-configuration issue.

That gap — between the clean messages D7 already covered and this one
misleading one — is exactly the kind of thing that is easy for both curl's own
suite and our own D7 pass to miss, which is why it's still open after both.

### C2, for completeness

C2 (no TLS backend) is real and still open too, but it is a `configure`-time
error (not a curl binary to run anything against), so it needs a different kind
of test — one that checks `configure`'s exit code and stderr, not a
`tests/data/testNNNN`-style curl test. We are not recommending it for this round;
it is lower priority and a reasonable later addition, not blocking D11.

## Important correction to the demo plan: this cannot show a gain under `default`

The team plan asked, where possible, for a D11 target that "also fires on
`default`," so statistic #2 (existing + generated tests, on `default`) shows a
non-zero gain. **That is not possible for any interaction from this set,
including this one** — [models/curl.yaml](../models/curl.yaml) gives `mime`,
`form-api`, `ldap`, `ldaps`, `hsts`, `alt-svc`, `http`, and `tls` all a
`default: enabled` value, and `results/default/config.yaml` changes none of
them. By construction, a silent constraint only fires when something is turned
*off*, and nothing is off under `default`. This is exactly why D7's 4 existing
tests already contribute 0 under `default` — the same will be true of any new
D11 test built from C1-C6, whichever one is picked. This isn't a gap in our
work; it's a structural fact about what "default" means here, worth saying
plainly to the advisor rather than chasing a config that can't exist.

## Recommendation for D11 round 1

Target **C6's silent case**: build curl with `mime: disabled` (and `form-api`
resolving to `disabled`, not requested explicitly), and assert that `curl --form`
fails — ideally with a test that checks today's actual (misleading) behavior,
exit 27 / "Out of memory," since that is what a real build does right now.

**No new build is needed.** The existing 2-way covering array already has 5 rows
built exactly this way — `mime: disabled`, `form-api: disabled` — in
[models/configs/covering-array/](../models/configs/covering-array/): `ca-01`,
`ca-04`, `ca-05`, `ca-09`, `ca-10`. Whoever has those builds (Rana's machine, per
the team's "all coverage runs on one machine" decision) can run the new test
against one of them directly, the same way `test9001`-`test9004` were checked
against D7's builds. For the skip-side check (the test must also skip cleanly on
a build where `form-api` is present), any of the existing `default`-like builds
works, using the already-established `form-api` feature tag (curl's own suite
already uses it for 9 tests, per Stage 2).

## What this task does not include

Writing the actual `tests/generated/testNNNN` file and verifying it pass/skip on
real builds is D11's job proper (Ebrar + Safiye), not this report. This report's
job was only to name the target and show, with a tool, that it is real and still
open.

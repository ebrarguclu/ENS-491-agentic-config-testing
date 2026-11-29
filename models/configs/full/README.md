# Full-configuration equivalents of the 8 D6 configurations

Full equivalents of the 8 hand-picked configurations used since D6
(`default`, `ldaps-no-ldap`, `no-tls`, `no-http`, `no-cookies`, `no-ftp`, `no-mail`,
`no-proxy`): every one of the 22 options gets an explicit value, none of them `auto`, as
"Full configurations" in [schema.md](../../schema.md) requires from D9 on.

## Why these are new files, not edits to the originals

[schema.md](../../schema.md#partial-configurations-d5-to-d7) is explicit that the
partial files in `models/configs/` are kept exactly as they are, because the results in
`results/` were produced with them. Editing them in place would silently change what a
re-run of, say, `ldaps-no-ldap.yaml` asks for, and make the published D6/D7 numbers
unreproducible. So `scripts/make_full_configs.py` writes a full equivalent of each one
to this folder instead, leaving every original file untouched.

## How a full equivalent is built

Start from the real default build on this Linux machine (no LDAP libraries): every
option at its documented default, `auto` resolved the way schema.md's
`full-default-linux` example resolves it (`ldap: disabled`, `ipv6: enabled`,
`zlib: enabled`, and `ldaps: disabled` since `ldap` is off). Then apply exactly the
explicit overrides the original partial file already has — nothing more.

This matters for `ldaps-no-ldap.yaml`: it deliberately asks for `ldap: disabled` and
`ldaps: enabled` together, on purpose, to exercise C1 (a silent constraint). The full
equivalent keeps asking for exactly that combination; it does not "fix" `ldaps` back to
`disabled` just because that is what the baseline would otherwise use.

## Verification

- `python3 scripts/config_tools.py check-full models/curl.yaml models/configs/full/*.yaml`
  — all 8 are full (every option present, none `auto`). The 8 originals in
  `models/configs/` correctly **fail** this same check (that is why they still need
  `check-full`-exempt, partial-aware handling, not a rewrite).
- `python3 scripts/config_tools.py flags models/curl.yaml models/configs/full/default.yaml`
  now prints one flag per option — 22 lines, not just the few the partial file
  mentioned.
- Built for real (curl `curl-8_17_0`, Linux): `default.yaml`'s full equivalent
  configures with exit 0 and the expected summary (`LDAP: no`, `HSTS: enabled`,
  `IPv6: enabled`, `zlib: enabled` — matching every requested value exactly, no
  constraint fires). `ldaps-no-ldap.yaml`'s full equivalent configures with exit 0 and
  reproduces C1 exactly as documented: `checking whether to support ldaps... LDAP needs
  to be enabled to support LDAPS`, final summary `LDAPS: no` even though `ldaps: enabled`
  was asked for.

## `config_tools.py check-full`

Added alongside these files: `config_tools.py check-full <model> <config> [<config> ...]`
checks that each configuration is full and reports exactly what is missing or wrong
otherwise. It does not change `config_tools.py flags` or `run_config.sh` — a partial
config still works there exactly as before, since partial configurations remain a valid,
documented style for the D5-D7 files. `check-full` is for configurations that are
supposed to be full: this folder and `models/configs/covering-array/`, both of which
pass it.

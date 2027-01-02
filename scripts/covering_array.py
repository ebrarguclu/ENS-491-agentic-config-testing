#!/usr/bin/env python3
"""Turns models/curl.yaml into a 2-way or 3-way covering array of full configurations.

  covering_array.py model-to-pict <model.yaml> <out.txt>
      Writes a PICT model file: one parameter line per option ("auto" excluded, since a
      covering array needs full configurations, see models/schema.md), followed by one
      IF/THEN line for every constraint, silent ones included. So PICT never writes a
      configuration in which curl would leave out something we asked for.

  covering_array.py rows-to-configs <model.yaml> <pict-output.tsv> <out-dir> [--prefix ca]
      Reads PICT's tab-separated output (one row per configuration) and writes one full
      configuration YAML per row to <out-dir>.

  covering_array.py silent-configs <model.yaml> <out-dir>
      Writes one configuration per silent constraint that breaks only that constraint.
      These are kept apart from the covering arrays: an array tests combinations, and
      these show what curl does when a rule is broken.

  covering_array.py verify <model.yaml> <configs-dir> [--strength 2|3] [--rules all|error]
                           [--built <results-dir>]
      Checks, independently of PICT, that every configuration is full, that none breaks a
      constraint, and that every possible combination of 2 (or 3) option values is in at
      least one configuration. A combination is possible if at least one configuration
      that respects every constraint contains it.
      With --built, the values come from the finished builds (results/<name>/summary.json)
      instead of from the configuration files. A combination that curl silently dropped is
      then reported as missing.
      --rules error uses only the constraints that stop the build. This is how our first
      arrays (ca-*, ca3-*) were made and checked.

This script does not build curl or run tests, see scripts/run_config.sh for that.
"""

import argparse
import itertools
import json
import sys
from pathlib import Path

import yaml


def die(message):
    print(f"error: {message}", file=sys.stderr)
    sys.exit(2)


def load_model(path):
    with open(path, encoding="utf-8") as f:
        model = yaml.safe_load(f)
    options = {o["id"]: o for o in model["options"]}
    constraints = model.get("constraints", [])
    return model, options, constraints


def full_values(option):
    """The values a *full* configuration may use for this option: never "auto"."""
    return [v for v in option["values"]]


def rule(constraint):
    """(option, value, alternatives) of a constraint: if option has value, at least one of
    the alternatives (option, value) must hold. None for kind "required" (C2), which a full
    configuration always meets."""
    if constraint["kind"] == "required":
        return None
    (if_id, if_val), = constraint["if"].items()
    if constraint["kind"] == "requires":
        alternatives = list(constraint["then"].items())
    elif constraint["kind"] == "requires-any":
        alternatives = [pair for item in constraint["then_any"] for pair in item.items()]
    else:
        die(f"{constraint['id']}: unknown constraint kind '{constraint['kind']}'")
    return if_id, if_val, alternatives


def broken_rules(values, constraints):
    """The ids of the constraints that a full configuration breaks."""
    broken = []
    for c in constraints:
        r = rule(c)
        if r and values[r[0]] == r[1] and not any(values[i] == v for i, v in r[2]):
            broken.append(c["id"])
    return broken


# --------------------------------------------------------------------- model-to-pict

def cmd_model_to_pict(model_path, out_path):
    model, options, constraints = load_model(model_path)

    lines = [
        f"# PICT model generated from {model_path} ({model['system']} {model['version']}).",
        "# Do not edit by hand -- regenerate with:",
        f"#   python3 scripts/covering_array.py model-to-pict {model_path} {out_path}",
        "#",
        "# One parameter per option (22 for curl). Values match the model's `values`",
        '# list exactly; "auto" is never a parameter value here, because every row of',
        "# a covering array must be a full configuration (models/schema.md).",
        "",
    ]
    for option in model["options"]:
        values = ", ".join(full_values(option))
        lines.append(f"{option['id']}: {values}")

    lines += [
        "",
        "# Every constraint of the model, silent ones included. If PICT does not know a",
        "# silent constraint, it writes configurations in which curl leaves out a feature",
        "# we asked for, and the combinations with that feature are not really tested.",
    ]
    count = 0
    for c in constraints:
        r = rule(c)
        if r is None:
            lines.append(f"# {c['id']}: nothing to add, every PICT parameter always gets a value")
            continue
        if_id, if_val, alternatives = r
        then = " OR ".join(f'[{i}] = "{v}"' for i, v in alternatives)
        lines.append(f"# {c['id']} ({c['on_violation']})")
        lines.append(f'IF [{if_id}] = "{if_val}" THEN {then};')
        count += 1

    Path(out_path).write_text("\n".join(lines) + "\n")
    print(f"Wrote {out_path}: {len(options)} parameters, {count} PICT constraint(s) "
          f"from {len(constraints)} constraint(s).")


# --------------------------------------------------------------------- rows-to-configs

def read_pict_tsv(path):
    lines = Path(path).read_text().splitlines()
    header = lines[0].split("\t")
    rows = []
    for line in lines[1:]:
        if not line.strip():
            continue
        values = line.split("\t")
        if len(values) != len(header):
            die(f"{path}: row has {len(values)} fields, expected {len(header)}: {line!r}")
        rows.append(dict(zip(header, values)))
    return rows


def cmd_rows_to_configs(model_path, tsv_path, out_dir, prefix):
    model, options, _ = load_model(model_path)
    rows = read_pict_tsv(tsv_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    missing_params = set(options) - set(rows[0].keys()) if rows else set()
    if missing_params:
        die(f"{tsv_path}: PICT output is missing option(s) {sorted(missing_params)}")

    width = len(str(len(rows)))
    for i, row in enumerate(rows, start=1):
        for option_id, option in options.items():
            if row[option_id] not in option["values"]:
                die(f"{tsv_path} row {i}: '{option_id}' = '{row[option_id]}' is not one of "
                    f"{option['values']}")
        write_config(model, out, f"{prefix}-{i:0{width}d}", row)

    print(f"Wrote {len(rows)} full configuration(s) to {out_dir}/ "
          f"({prefix}-{'1':0>{width}}.yaml .. {prefix}-{len(rows):0{width}d}.yaml)")


def write_config(model, out, name, values, comment=()):
    labels = {"protocol": "protocols", "feature": "features", "library": "libraries"}
    lines = [*(f"# {line}" for line in comment), f"name: {name}", f"system: {model['system']}",
             "values:"]
    for category, label in labels.items():
        in_category = [o["id"] for o in model["options"] if o["category"] == category]
        if in_category:
            lines.append(f"  # {label} ({len(in_category)})")
            lines += [f"  {option_id}: {values[option_id]}" for option_id in in_category]
    (out / f"{name}.yaml").write_text("\n".join(lines) + "\n")


# --------------------------------------------------------------------- silent-configs

def cmd_silent_configs(model_path, out_dir):
    """Everything on, except what the constraint needs and the other options that need the
    same thing. So only one constraint is broken."""
    model, options, constraints = load_model(model_path)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    others = {o: [v for v in options[o]["values"]] for o in options}

    def second_value(option_id, value):
        return next(v for v in others[option_id] if v != value)

    on = {o: options[o]["values"][0] for o in options}
    for c in constraints:
        if c["on_violation"] != "silent":
            continue
        if_id, if_val, alternatives = rule(c)
        values = dict(on)
        for option_id, value in alternatives:
            values[option_id] = second_value(option_id, value)
        while True:
            fix = [x for x in broken_rules(values, constraints) if x != c["id"]]
            if not fix:
                break
            other = rule(next(x for x in constraints if x["id"] == fix[0]))
            if other[0] == if_id:
                die(f"{c['id']} cannot be broken alone")
            values[other[0]] = second_value(other[0], other[1])
        if values[if_id] != if_val or broken_rules(values, constraints) != [c["id"]]:
            die(f"{c['id']}: could not build a configuration that breaks only this rule")
        needs = " or ".join(i for i, _ in alternatives)
        name = f"silent-{c['id'].lower()}"
        write_config(model, out, name, values,
                     [f"Breaks only {c['id']}: {if_id} needs {needs}. Generated by",
                      "scripts/covering_array.py silent-configs."])
        print(f"{name}: {if_id} on, {needs} off")


# --------------------------------------------------------------------- verify

def is_full(config_values, options):
    problems = []
    for option_id, option in options.items():
        if option_id not in config_values:
            problems.append(f"missing option '{option_id}'")
            continue
        value = config_values[option_id]
        if value == "auto":
            problems.append(f"'{option_id}' is 'auto', not a real value")
        elif value not in option["values"]:
            problems.append(f"'{option_id}' = '{value}' is not one of {option['values']}")
    extra = set(config_values) - set(options)
    if extra:
        problems.append(f"unknown option(s) {sorted(extra)}")
    return problems


def possible_projections(options, constraints):
    """A function that says whether some valid configuration contains given values."""
    involved = sorted({i for c in constraints if rule(c)
                       for i in [rule(c)[0], *(a for a, _ in rule(c)[2])]})
    valid = [values for values in
             (dict(zip(involved, v)) for v in
              itertools.product(*(options[i]["values"] for i in involved)))
             if not broken_rules(values, constraints)]
    cache = {}

    def possible(ids, vals):
        part = tuple((i, v) for i, v in zip(ids, vals) if i in involved)
        if part not in cache:
            cache[part] = any(all(values[i] == v for i, v in part) for values in valid)
        return cache[part]

    return possible


def cmd_verify(model_path, configs_dir, strength=2, rules="all", built=None):
    model, options, constraints = load_model(model_path)
    if rules == "error":
        constraints = [c for c in constraints if c["on_violation"] == "error"]
    option_ids = list(options)
    paths = sorted(Path(configs_dir).glob("*.yaml"))
    if not paths:
        die(f"no .yaml files found in {configs_dir}")

    configs = {}
    ok = True

    for path in paths:
        data = yaml.safe_load(path.read_text())
        values = data.get("values") or {}
        problems = is_full(values, options)
        if problems:
            ok = False
            print(f"NOT FULL: {path.name}: {'; '.join(problems)}")
            continue
        violations = broken_rules(values, constraints)
        if violations:
            ok = False
            print(f"BREAKS A CONSTRAINT: {path.name}: {', '.join(violations)}")
            continue
        if built:
            summary = Path(built) / data["name"] / "summary.json"
            if not summary.exists():
                die(f"{summary} not found, run this configuration first")
            real = (json.loads(summary.read_text()).get("built") or {}).get("values")
            if not real:
                die(f"{summary} does not say what was really built (made before this check)")
            values = real
        configs[path.name] = values

    print(f"{len(configs)} of {len(paths)} configuration(s) are full and respect every "
          f"{'constraint' if rules == 'all' else 'error-type constraint'}.")
    possible = possible_projections(options, constraints)

    seen = set()
    for values in configs.values():
        for ids in itertools.combinations(option_ids, strength):
            seen.add((ids, tuple(values[i] for i in ids)))

    missing = []
    required = impossible = 0
    for ids in itertools.combinations(option_ids, strength):
        for vals in itertools.product(*(options[i]["values"] for i in ids)):
            if not possible(ids, vals):
                impossible += 1
                continue
            required += 1
            if (ids, vals) not in seen:
                missing.append(" & ".join(f"{i}={v}" for i, v in zip(ids, vals)))

    what = "pairs" if strength == 2 else f"{strength}-way combinations"
    where = "in the finished builds" if built else "in the configuration files"
    print(f"{required + impossible} {what} in total, {impossible} impossible because of the "
          f"constraints, {required} possible.")
    if missing:
        ok = False
        print(f"MISSING {where}: {len(missing)} of {required} possible {what}:")
        for m in missing[:40]:
            print(f"  {m}")
        if len(missing) > 40:
            print(f"  ... and {len(missing) - 40} more")
    else:
        print(f"All {required} possible {what} are {where}.")

    sys.exit(0 if ok else 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)

    m2p = commands.add_parser("model-to-pict")
    m2p.add_argument("model")
    m2p.add_argument("out")

    r2c = commands.add_parser("rows-to-configs")
    r2c.add_argument("model")
    r2c.add_argument("tsv")
    r2c.add_argument("out_dir")
    r2c.add_argument("--prefix", default="ca")

    silent = commands.add_parser("silent-configs")
    silent.add_argument("model")
    silent.add_argument("out_dir")

    verify = commands.add_parser("verify")
    verify.add_argument("model")
    verify.add_argument("configs_dir")
    verify.add_argument("--strength", type=int, choices=(2, 3), default=2)
    verify.add_argument("--rules", choices=("all", "error"), default="all")
    verify.add_argument("--built", metavar="RESULTS_DIR")

    args = parser.parse_args()
    if args.command == "model-to-pict":
        cmd_model_to_pict(args.model, args.out)
    elif args.command == "rows-to-configs":
        cmd_rows_to_configs(args.model, args.tsv, args.out_dir, args.prefix)
    elif args.command == "silent-configs":
        cmd_silent_configs(args.model, args.out_dir)
    else:
        cmd_verify(args.model, args.configs_dir, args.strength, args.rules, args.built)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Looks for silent constraints in curl's C code by compiling, not by reading.

  scan_constraints.py <curl-copy> [--threads N]

For every pair of options X and Y it compiles curl's library twice with Y off: once with X
on and once with X off. If the two compiled files are identical, turning X on did nothing,
so X silently needs Y. This checks all 22 x 21 pairs of the model, in about a minute.

Rules of the form "X needs Y or Z" do not show in pairs, so the scan also compiles X with
only one other option on, and lists which single options bring in X's own functions.

It looks only at the C code. Rules that are in configure.ac (C1 to C6) show here only if the
C code has them too; C3 (hsts needs tls) is in configure.ac alone.

<curl-copy> is a separate clone of curl-8_17_0, configured and built once with everything on
(the flags of models/configs/default-all-on.yaml). Do not use systems/curl.
"""

import argparse
import concurrent.futures
import hashlib
import itertools
import re
import subprocess
import sys
import tempfile
from pathlib import Path

DISABLE = {
    "http": "HTTP", "ftp": "FTP", "smtp": "SMTP", "imap": "IMAP", "pop3": "POP3",
    "telnet": "TELNET", "tftp": "TFTP", "dict": "DICT", "mqtt": "MQTT", "ldap": "LDAP",
    "ldaps": "LDAPS", "proxy": "PROXY", "cookies": "COOKIES", "http-auth": "HTTP_AUTH",
    "mime": "MIME", "form-api": "FORM_API", "alt-svc": "ALTSVC", "hsts": "HSTS",
    "verbose": "VERBOSE_STRINGS",
}
USE = {"ipv6": "USE_IPV6", "tls": "USE_OPENSSL", "zlib": "HAVE_LIBZ"}
OPTIONS = [*DISABLE, *USE]
ALL_ON = frozenset(OPTIONS)
# Options that can need "one of several" others: a function that only the real code has.
OWN_FUNCTION = {"mime": "_Curl_mime_read"}


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("curl")
    parser.add_argument("--threads", type=int, default=8)
    args = parser.parse_args()
    lib = Path(args.curl).resolve() / "lib"
    config = lib / "curl_config.h"
    if not config.exists():
        sys.exit(f"error: {config} not found, configure this copy first")
    base = config.read_text()
    for name in DISABLE.values():
        if f"/* #undef CURL_DISABLE_{name} */" not in base:
            sys.exit(f"error: CURL_DISABLE_{name} is set, configure this copy with everything on")
    cppflags = re.search(r"^CPPFLAGS = (.*)$", (lib / "Makefile").read_text(), re.M).group(1).split()

    work = Path(tempfile.mkdtemp(prefix="scan-constraints-"))
    # The whole library as one file, made with curl's own script.
    sources = sorted(str(p.relative_to(lib)) for p in lib.glob("**/*.c") if "unity" not in p.name)
    unity = work / "unity.c"
    unity.write_text("".join(f'#include "{s}"\n' for s in sources))

    def compile_with(on):
        """(hash of the compiled library, its functions) with only these options on."""
        text = base
        off = ALL_ON - on
        # form-api without mime does not compile, configure stops first (C6).
        if "mime" in off:
            off = off | {"form-api"}
        for option in off:
            if option in DISABLE:
                macro = f"CURL_DISABLE_{DISABLE[option]}"
                text = text.replace(f"/* #undef {macro} */", f"#define {macro} 1")
            else:
                text = re.sub(rf"(?m)^#define {USE[option]} .*$", "", text)
        folder = work / hashlib.sha1(",".join(sorted(on)).encode()).hexdigest()[:16]
        folder.mkdir()
        # curl_setup.h includes "curl_config.h". lib/ has one too, which is moved away below.
        (folder / "curl_config.h").write_text(text)
        out = folder / "lib.o"
        run = subprocess.run(
            ["cc", "-c", "-O0", "-w", "-DNDEBUG", "-DBUILDING_LIBCURL", "-DCURL_STATICLIB",
             "-DHAVE_CONFIG_H", f"-I{folder}", f"-I{lib}", f"-I{lib.parent / 'include'}", *cppflags,
             str(unity), "-o", str(out)], capture_output=True, text=True)
        if run.returncode:
            sys.exit(f"error: does not compile with {sorted(on)}:\n{run.stderr[:1000]}")
        symbols = subprocess.run(["nm", str(out)], capture_output=True, text=True).stdout
        digest = hashlib.sha1(out.read_bytes()).hexdigest()
        out.unlink()
        return digest, set(re.findall(r" [Tt] (\S+)", symbols))

    wanted = {ALL_ON} | {ALL_ON - {x} for x in OPTIONS}
    wanted |= {ALL_ON - set(pair) for pair in itertools.combinations(OPTIONS, 2)}
    wanted |= {frozenset([x, y]) for x in OWN_FUNCTION for y in OPTIONS}
    wanted = list(wanted)

    saved = lib / "curl_config.h.scan"
    config.rename(saved)  # so that the compiler can only find ours
    try:
        with concurrent.futures.ThreadPoolExecutor(args.threads) as pool:
            built = dict(zip(wanted, pool.map(compile_with, wanted)))
    finally:
        saved.rename(config)

    print(f"Compiled {len(built)} variants of curl's library.\n")
    print("X silently needs Y (with Y off, the library is identical with X on and off):")
    for x, y in itertools.permutations(OPTIONS, 2):
        if built[ALL_ON - {y}][0] == built[ALL_ON - {x, y}][0]:
            print(f"  {x} needs {y}")
    print("\nX needs at least one of several options:")
    for x, function in OWN_FUNCTION.items():
        works = [y for y in OPTIONS if function in built[frozenset([x, y])][1] and y != x]
        print(f"  {x} needs one of: {', '.join(works)}")


if __name__ == "__main__":
    main()

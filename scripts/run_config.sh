#!/usr/bin/env bash
#
# run_config.sh: build curl with one configuration, run its tests, save the results.
#
# Usage (from anywhere):
#   scripts/run_config.sh [--new-tests <folder>] <configuration-file> [tests to run]
#
# Examples:
#   scripts/run_config.sh models/configs/no-ftp.yaml 1 to 100    # tests 1 to 100
#   scripts/run_config.sh models/configs/no-ftp.yaml             # all tests
#
# With --new-tests (for example tests/generated), the tests in that folder run after the
# existing ones, on the same build. results/<name>/ then has the existing tests alone (T),
# and results/<name>-with-new/ has the existing and the new tests together (T and T').
#
# Several configurations can run at the same time if each run has its own copy of curl
# (set CURL_DIR). JOBS sets how many files are compiled at once.
#
# Results go to results/<configuration-name>/ (an earlier run with that name is replaced):
#   config.yaml        the configuration that was used
#   build.log          output of configure and make
#   tests.log          output of curl's test runner
#   curl_version.txt   `curl --version` of the curl that was really built
#   curlinfo.txt       curl's own list of built features, for the options that
#                      `curl --version` does not show
#   summary.json       build result, passed/failed/skipped counts and coverage
#   coverage/          lcov.info (line, function and branch coverage data) and lcov.log
#
# Exit code: 0 = built and no test failed, 1 = build failed or a test failed,
# 2 = could not start (bad arguments, missing setup).
#
# First-time setup: see scripts/README.md.

set -u

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
CURL_DIR="${CURL_DIR:-$REPO_ROOT/systems/curl}"
MODEL="$REPO_ROOT/models/curl.yaml"
PYTHON="$REPO_ROOT/.venv/bin/python"
TOOLS="$REPO_ROOT/scripts/config_tools.py"
JOBS="${JOBS:-$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 2)}"

# ---- 1. check the input and the setup ----------------------------------------
NEW_TESTS=""
if [ "${1:-}" = "--new-tests" ]; then
  [ -d "${2:-}" ] || { echo "error: --new-tests needs a folder"; exit 2; }
  NEW_TESTS="$(cd "$2" && pwd)"
  shift 2
fi
if [ "$#" -lt 1 ]; then
  sed -n '3,20p' "$0" | sed 's/^# \{0,1\}//'
  exit 2
fi
CONFIG="$1"
shift
TEST_ARGS=("$@")

[ -f "$CONFIG" ] || { echo "error: configuration file not found: $CONFIG"; exit 2; }
[ -d "$CURL_DIR/.git" ] || { echo "error: curl not found in $CURL_DIR (see systems/README.md)"; exit 2; }
[ -x "$PYTHON" ] || { echo "error: $PYTHON not found (see 'First-time setup' in scripts/README.md)"; exit 2; }

# ---- 2. clean up the machine's environment -----------------------------------
# XAMPP ships a pkg-config with broken paths, which makes the build fail. Hide it for
# this script only. Nothing outside this script is changed.
PATH="$(echo "$PATH" | tr ':' '\n' | grep -vi xampp | paste -sd: -)"
export PATH

command -v lcov >/dev/null 2>&1 || { echo "error: lcov not found (see 'First-time setup' in scripts/README.md)"; exit 2; }

# lcov skips branch coverage unless asked. The setting was renamed in lcov 2.0.
# lcov 2.x also stops when a line is hit but none of its branches is. With Apple Clang
# this happens for a handful of branches whose condition spans several lines (4 of about
# 35,000 in our test run), so we report them as warnings in lcov.log instead.
LCOV_MAJOR="$(lcov --version 2>/dev/null | sed -n 's/.*version \([0-9][0-9]*\).*/\1/p')"
if [ "${LCOV_MAJOR:-1}" -ge 2 ]; then
  LCOV_OPTS=(--rc branch_coverage=1 --ignore-errors inconsistent,inconsistent)
else
  LCOV_OPTS=(--rc lcov_branch_coverage=1)
fi

# On macOS, Homebrew's plain `openssl` is version 4, which curl 8.17.0 cannot use.
OPENSSL_FLAG="--with-openssl"
if [ "$(uname)" = "Darwin" ] && command -v brew >/dev/null 2>&1; then
  OPENSSL_PREFIX="$(brew --prefix openssl@3)"
  [ -d "$OPENSSL_PREFIX" ] || { echo "error: run 'brew install openssl@3' first"; exit 2; }
  export PKG_CONFIG_PATH="$OPENSSL_PREFIX/lib/pkgconfig"
  OPENSSL_FLAG="--with-openssl=$OPENSSL_PREFIX"
fi

# ---- 3. turn the configuration into configure flags --------------------------
FLAGS_OUTPUT="$("$PYTHON" "$TOOLS" flags "$MODEL" "$CONFIG")" || exit 2
NAME="$(echo "$FLAGS_OUTPUT" | sed -n 's/^name=//p')"

# libpsl is not one of our options, but configure stops if it is missing.
FLAGS=(--without-libpsl)
while IFS= read -r flag; do
  case "$flag" in
    name=*) ;;
    --with-openssl) FLAGS+=("$OPENSSL_FLAG") ;;
    *) FLAGS+=("$flag") ;;
  esac
done <<< "$FLAGS_OUTPUT"

RESULTS="$REPO_ROOT/results/$NAME"
mkdir -p "$RESULTS"
rm -f "$RESULTS/build.log" "$RESULTS/tests.log" "$RESULTS/curl_version.txt" \
  "$RESULTS/curlinfo.txt" "$RESULTS/summary.json"
rm -rf "$RESULTS/coverage"
cp "$CONFIG" "$RESULTS/config.yaml"
BUILD_LOG="$RESULTS/build.log"

echo "Configuration: $NAME"
echo "Flags:         ${FLAGS[*]}"

# ---- 4. build ----------------------------------------------------------------
CONFIGURE_EXIT=""
MAKE_EXIT=""
TESTS_BUILD_EXIT=""
RUNTESTS_EXIT=""
TEST_SECONDS=""
SECONDS=0

# Remove the previous build, so nothing from another configuration is left behind.
[ -f "$CURL_DIR/Makefile" ] && (cd "$CURL_DIR" && make distclean) >/dev/null 2>&1
# Coverage counters from another configuration would mix into this one.
(cd "$CURL_DIR" && find . \( -name '*.gcda' -o -name '*.gcno' \) -delete)
if [ ! -x "$CURL_DIR/configure" ]; then
  echo "Preparing the build files (autoreconf)..."
  (cd "$CURL_DIR" && autoreconf -fi) >> "$BUILD_LOG" 2>&1
fi

echo "[1/4] configure..."
# --coverage: count how many times each line runs (gcov format, with gcc and with clang).
# -O0: no optimisation, so the counts match the source lines.
(cd "$CURL_DIR" && CPPFLAGS="-DNDEBUG" CFLAGS="--coverage -O0 -g" LDFLAGS="--coverage" \
  ./configure "${FLAGS[@]}") >> "$BUILD_LOG" 2>&1
CONFIGURE_EXIT=$?

if [ "$CONFIGURE_EXIT" -eq 0 ]; then
  echo "[2/4] make..."
  (cd "$CURL_DIR" && make -j"$JOBS") >> "$BUILD_LOG" 2>&1
  MAKE_EXIT=$?
fi
if [ "$MAKE_EXIT" = "0" ]; then
  (cd "$CURL_DIR" && make -j"$JOBS" -C tests) >> "$BUILD_LOG" 2>&1
  TESTS_BUILD_EXIT=$?
  "$CURL_DIR/src/curl" --version > "$RESULTS/curl_version.txt" 2>&1
  "$CURL_DIR/src/curlinfo" > "$RESULTS/curlinfo.txt" 2>&1
  # curlinfo says "Mime: ON" even when the MIME code is replaced by empty functions (C10).
  # Curl_mime_read exists only in the real code, so look for it in the library.
  if nm "$CURL_DIR/lib/.libs/libcurl.a" 2>/dev/null | grep -Eq ' T _?Curl_mime_read$'; then
    echo "mime-code: ON" >> "$RESULTS/curlinfo.txt"
  else
    echo "mime-code: OFF" >> "$RESULTS/curlinfo.txt"
  fi
fi
BUILD_SECONDS=$SECONDS

# collect_coverage RESULTS_DIR: writes RESULTS_DIR/coverage/lcov.info from the counters as
# they are now. The counters add up over everything that ran on this build.
collect_coverage() {
  local coverage="$1/coverage"
  mkdir -p "$coverage"
  (
    cd "$CURL_DIR" || exit 1
    # Every lcov call gets "${LCOV_OPTS[@]}", otherwise that step drops the branch data.
    # The zero-count map of all compiled code, so code the tests never reach still counts.
    lcov "${LCOV_OPTS[@]}" --capture --initial --directory lib --directory src \
      --output-file "$coverage/base.info"
    # The real counts. This fails if no test ran at all, and then only the map is used.
    lcov "${LCOV_OPTS[@]}" --capture --directory lib --directory src \
      --output-file "$coverage/tests.info"
    if [ -s "$coverage/tests.info" ]; then
      lcov "${LCOV_OPTS[@]}" --add-tracefile "$coverage/base.info" \
        --add-tracefile "$coverage/tests.info" --output-file "$coverage/all.info"
    else
      cp "$coverage/base.info" "$coverage/all.info"
    fi
    # Keep curl's own code only, not system headers.
    lcov "${LCOV_OPTS[@]}" --extract "$coverage/all.info" "$CURL_DIR/lib/*" "$CURL_DIR/src/*" \
      --output-file "$coverage/lcov.info"
  ) > "$coverage/lcov.log" 2>&1
  # Without the real counts the result would look like 0% coverage. Say so loudly.
  if [ ! -s "$coverage/tests.info" ]; then
    echo "WARNING: lcov could not read the test counts, so coverage is not real. See $coverage/lcov.log"
  fi
  # Use the same file names for every copy of curl, so that runs can be merged.
  if [ "$CURL_DIR" != "$REPO_ROOT/systems/curl" ] && [ -f "$coverage/lcov.info" ]; then
    sed "s|^SF:$CURL_DIR/|SF:$REPO_ROOT/systems/curl/|" "$coverage/lcov.info" > "$coverage/all.info" \
      && mv "$coverage/all.info" "$coverage/lcov.info"
  fi
  rm -f "$coverage/base.info" "$coverage/tests.info" "$coverage/all.info"
}

# ---- 5. run the tests and collect coverage -----------------------------------
NEW_RUNTESTS_EXIT=""
NEW_IDS=()
if [ "$TESTS_BUILD_EXIT" = "0" ]; then
  echo "[3/4] Running tests: ${TEST_ARGS[*]:-all}..."
  SECONDS=0
  # -a: keep going after a failed test. -n: do not use valgrind.
  (cd "$CURL_DIR/tests" && perl runtests.pl -a -n ${TEST_ARGS[@]+"${TEST_ARGS[@]}"}) \
    > "$RESULTS/tests.log" 2>&1
  RUNTESTS_EXIT=$?
  TEST_SECONDS=$SECONDS

  echo "[4/4] Collecting coverage..."
  collect_coverage "$RESULTS"

  # ---- 6. the new tests, on the same build ------------------------------------
  if [ -n "$NEW_TESTS" ]; then
    WITH_NEW="$RESULTS-with-new"
    mkdir -p "$WITH_NEW"
    rm -rf "$WITH_NEW/coverage"
    rm -f "$WITH_NEW/tests.log" "$WITH_NEW/summary.json"
    cp "$RESULTS/config.yaml" "$RESULTS/curl_version.txt" "$RESULTS/curlinfo.txt" "$WITH_NEW/"
    for file in "$NEW_TESTS"/test[0-9]*; do
      id="${file##*/test}"
      [ ! -e "$CURL_DIR/tests/data/test$id" ] || { echo "error: curl already has test$id"; exit 2; }
      NEW_IDS+=("$id")
    done
    echo "New tests, same build: ${NEW_IDS[*]}..."
    for id in "${NEW_IDS[@]}"; do cp "$NEW_TESTS/test$id" "$CURL_DIR/tests/data/"; done
    SECONDS=0
    (cd "$CURL_DIR/tests" && perl runtests.pl -a -n "${NEW_IDS[@]}") > "$WITH_NEW/tests.log" 2>&1
    NEW_RUNTESTS_EXIT=$?
    NEW_TEST_SECONDS=$SECONDS
    for id in "${NEW_IDS[@]}"; do rm -f "$CURL_DIR/tests/data/test$id"; done
    collect_coverage "$WITH_NEW"
  fi
else
  echo "Build failed, see $BUILD_LOG"
fi

# ---- 7. write summary.json ---------------------------------------------------
# write_summary RESULTS_DIR NAME TEST_SELECTION RUNTESTS_EXIT TEST_SECONDS
write_summary() {
  "$PYTHON" "$TOOLS" summary "$1" \
    --name "$2" \
    --machine "$(uname -sm)" \
    --curl-source "$(git -C "$CURL_DIR" describe --tags 2>/dev/null || echo unknown)" \
    --date "$(date '+%Y-%m-%d %H:%M')" \
    --flags="${FLAGS[*]}" \
    --test-args="$3" \
    --configure-exit "$CONFIGURE_EXIT" \
    --make-exit "$MAKE_EXIT" \
    --tests-build-exit "$TESTS_BUILD_EXIT" \
    --runtests-exit "$4" \
    --build-seconds "$BUILD_SECONDS" \
    --test-seconds "$5"
}
write_summary "$RESULTS" "$NAME" "${TEST_ARGS[*]:-}" "$RUNTESTS_EXIT" "$TEST_SECONDS"
STATUS=$?
if [ -n "$NEW_RUNTESTS_EXIT" ]; then
  # The test counts are those of the new tests. The coverage is of both together.
  write_summary "$WITH_NEW" "$NAME-with-new" "new tests ${NEW_IDS[*]}, after the existing ones" \
    "$NEW_RUNTESTS_EXIT" "$NEW_TEST_SECONDS" || STATUS=1
fi
exit "$STATUS"

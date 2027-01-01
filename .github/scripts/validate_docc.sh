#!/bin/bash
# Validates every Sources/<Module>/<Module>.docc catalog of the package in the current directory.
# Usage: SCHEME=<package scheme> validate_docc.sh
set -uo pipefail
: "${SCHEME:?set SCHEME to the scheme that builds the modules}"

SCRIPTS="$(cd "$(dirname "$0")" && pwd)"
OUT="$PWD/artifacts/docc"
DERIVED="$PWD/.build/docc-derived-data"

shopt -s nullglob
CATALOGS=(Sources/*/*.docc)
if [ "${#CATALOGS[@]}" -eq 0 ]; then
  echo "error: no Sources/<Module>/<Module>.docc catalog found"
  exit 1
fi

rm -rf "$OUT" && mkdir -p "$OUT"

# A new -D value on every run forces the modules to be compiled again. An incremental
# build that skips them writes no symbol graph.
RUN_ID="$(date +%s)"
# The flags go per target name: some dependencies do not build with a global OTHER_SWIFT_FLAGS.
SETTINGS=('OTHER_SWIFT_FLAGS=$(inherited) $(DOCC_FLAGS_$(TARGET_NAME))')
for catalog in "${CATALOGS[@]}"; do
  module="$(basename "$catalog" .docc)"
  if [ "$catalog" != "Sources/$module/$module.docc" ]; then
    echo "error: $catalog must be named after its module's folder"
    exit 1
  fi
  mkdir -p "$OUT/graphs/$module"
  SETTINGS+=("DOCC_FLAGS_$module=-emit-symbol-graph -emit-symbol-graph-dir $OUT/graphs/$module -symbol-graph-minimum-access-level public -emit-extension-block-symbols -D DOCC_RUN_$RUN_ID")
done

CLONES=()
if [ -n "${CLONED_PACKAGES_DIR:-}" ]; then
  CLONES=(-clonedSourcePackagesDirPath "$CLONED_PACKAGES_DIR")
fi

if ! xcodebuild build -scheme "$SCHEME" -destination 'generic/platform=iOS Simulator' \
  ARCHS=arm64 ONLY_ACTIVE_ARCH=YES CODE_SIGNING_ALLOWED=NO \
  -derivedDataPath "$DERIVED" ${CLONES[@]+"${CLONES[@]}"} "${SETTINGS[@]}" >"$OUT/build.log" 2>&1; then
  grep -E 'error:' "$OUT/build.log" | head -50
  echo "error: the build failed (see $OUT/build.log)"
  exit 1
fi

FAILED=0
for catalog in "${CATALOGS[@]}"; do
  module="$(basename "$catalog" .docc)"
  archive="$OUT/$module.doccarchive"
  if grep -rq '@_exported import' "Sources/$module"; then
    python3 "$SCRIPTS/filter_symbol_graphs.py" "$OUT/graphs/$module" "$module" || exit 1
  fi
  if ! xcrun docc convert "$catalog" \
    --additional-symbol-graph-dir "$OUT/graphs/$module" \
    --fallback-display-name "$module" \
    --fallback-bundle-identifier "docc.$module" \
    --output-dir "$archive" \
    --warnings-as-errors >"$OUT/$module.log" 2>&1; then
    cat "$OUT/$module.log"
    FAILED=1
    continue
  fi
  python3 "$SCRIPTS/check_docc_archive.py" "$archive" "$module" "$catalog" || FAILED=1
done

[ "$FAILED" -eq 0 ] && echo "DocC is valid" || echo "error: DocC validation failed"
exit "$FAILED"

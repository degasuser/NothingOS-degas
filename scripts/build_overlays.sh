#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
AAPT2="${AAPT2:-/home/antigravity/tools/aapt2}"
FRAMEWORK_RES="${1:?Usage: build_overlays.sh <framework-res.apk> <out_dir> <keystore.jks>}"
OUT_DIR="${2:?Usage: build_overlays.sh <framework-res.apk> <out_dir> <keystore.jks>}"
KEYSTORE="${3:?Usage: build_overlays.sh <framework-res.apk> <out_dir> <keystore.jks>}"
KS_PASS="${KS_PASS:-nothingdegas}"
KS_ALIAS="${KS_ALIAS:-rro}"

mkdir -p "$OUT_DIR"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

build_rro() {
    local name="$1"
    local src_dir="$REPO_DIR/overlays/$name"
    echo "==> Compiling RRO: $name"
    "$AAPT2" compile --dir "$src_dir/res" -o "$TMP_DIR/${name}_res.zip"
    "$AAPT2" link \
        -I "$FRAMEWORK_RES" \
        --manifest "$src_dir/AndroidManifest.xml" \
        -o "$TMP_DIR/${name}_unaligned.apk" \
        --min-sdk-version 34 \
        --target-sdk-version 37 \
        --auto-add-overlay \
        --keep-raw-values \
        "$TMP_DIR/${name}_res.zip"
    zipalign -f -p 4 "$TMP_DIR/${name}_unaligned.apk" "$TMP_DIR/${name}_aligned.apk"
    apksigner sign \
        --ks "$KEYSTORE" \
        --ks-key-alias "$KS_ALIAS" \
        --ks-pass "pass:$KS_PASS" \
        --key-pass "pass:$KS_PASS" \
        --v1-signing-enabled false \
        --v2-signing-enabled true \
        --v3-signing-enabled true \
        --out "$OUT_DIR/${name}.apk" \
        "$TMP_DIR/${name}_aligned.apk"
    rm -f "$OUT_DIR/${name}.apk.idsig"
    zipalign -c 4 "$OUT_DIR/${name}.apk"
    apksigner verify --verbose "$OUT_DIR/${name}.apk" | grep -E "Verified using"
    echo "    OK: $OUT_DIR/${name}.apk ($(stat -c%s "$OUT_DIR/${name}.apk") bytes)"
}

build_rro "DegasFrameworkResOverlay"
build_rro "DegasSystemUIOverlay"
build_rro "DegasSettingsOverlay"

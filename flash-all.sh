#!/usr/bin/env bash
# Nothing OS 5.0 Hybrid Port (Galaxian MTK + Phone 3 Metroid features)
# for Xiaomi 14T (degas) on base OS3.0.306.0.WNEEUXM
#
# Run with Xiaomi 14T in BOOTLOADER (Fastboot) mode (Power + Vol-) connected via USB.
set -euo pipefail
cd "$(dirname "$0")"

FB="${FASTBOOT:-fastboot}"
command -v "$FB" >/dev/null || { echo "ERROR: fastboot not found. Install Android platform-tools."; exit 1; }

if [ -f SHA256SUMS ]; then
    echo "==> Verifying image SHA256 checksums..."
    sha256sum -c SHA256SUMS
fi

for f in system.img system_ext.img product.img vbmeta.img vbmeta_system.img vbmeta_vendor.img; do
    [ -f "$f" ] || { echo "ERROR: Missing $f in $(pwd)"; exit 1; }
done

echo "==> Checking connected device..."
PROD="$("$FB" getvar product 2>&1 | awk '/^product:/{print $2}' | tr -d '\r')"
if [ "$PROD" != "degas" ]; then
    echo "ERROR: Expected Xiaomi 14T (degas), got: '$PROD'"
    exit 1
fi

SLOT="$("$FB" getvar current-slot 2>&1 | awk '/^current-slot:/{print $2}' | tr -d '\r')"
if [ "$SLOT" = "a" ]; then
    OTHER="b"
elif [ "$SLOT" = "b" ]; then
    OTHER="a"
else
    echo "WARNING: Could not detect current-slot ('$SLOT'), defaulting active=a inactive=b"
    SLOT="a"
    OTHER="b"
fi
echo "==> Detected Xiaomi 14T (degas), active slot: $SLOT (inactive: $OTHER)"

echo "==> Disabling AVB / dm-verity on stock OS3.0.306.0.WNEEUXM vbmeta..."
"$FB" --disable-verity --disable-verification flash vbmeta vbmeta.img
"$FB" --disable-verity --disable-verification flash vbmeta_system vbmeta_system.img
"$FB" --disable-verity --disable-verification flash vbmeta_vendor vbmeta_vendor.img

echo "==> Rebooting to fastbootd (userspace fastboot)..."
"$FB" reboot fastboot
sleep 5
until "$FB" getvar is-userspace 2>&1 | grep -qi "is-userspace: yes"; do
    sleep 2
done
echo "==> Device is in fastbootd."

echo "==> Canceling any pending Virtual A/B snapshot merge (safe if none)..."
"$FB" snapshot-update cancel 2>/dev/null || true

echo "==> Freeing super space & removing HyperOS mi_ext overlay partition..."
for p in "mi_ext_${SLOT}" "mi_ext_${OTHER}" "product_${OTHER}" "system_ext_${OTHER}" "system_${OTHER}" "mi_ext_${SLOT}-cow" "product_${SLOT}-cow" "system_ext_${SLOT}-cow" "system_${SLOT}-cow"; do
    "$FB" delete-logical-partition "$p" 2>/dev/null || true
done

echo "==> Flashing Nothing OS 5.0 Hybrid logical partitions (active slot: $SLOT)..."
"$FB" flash system system.img
"$FB" flash system_ext system_ext.img
"$FB" flash product product.img

echo ""
read -rp "Wipe userdata? REQUIRED when switching from HyperOS or another ROM [Y/n]: " w
if [ "${w:-Y}" != "n" ] && [ "${w:-Y}" != "N" ]; then
    "$FB" -w
fi

echo "==> Rebooting into Nothing OS 5.0..."
"$FB" reboot
echo "==> Done! First boot takes 3-5 minutes."

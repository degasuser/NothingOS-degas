#!/usr/bin/env bash
# Reproducible Nothing OS 5.0 Hybrid Port Builder for Xiaomi 14T (degas)
# Base:  Xiaomi 14T (degas_eea) HyperOS OS3.0.306.0.WNEEUXM (Android 16 / Vendor API 34)
# Donor: Nothing Phone (3a) Lite Galaxian_C5.0-261215-1801 (Nothing OS 5.0 / Android 17 MTK)
#      + Nothing Phone (3) Metroid_C5.0-261127-1550 (EssentialApps, AICore, Flagship feature bits)
set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")" && pwd)"
WORK_DIR="${WORK_DIR:-$PWD/work}"
OUT_DIR="${OUT_DIR:-$WORK_DIR/out}"

DEGAS_ZIP="${DEGAS_ZIP:-$WORK_DIR/dl/degas/degas_os3.0.306.zip}"
GALAXIAN_DIR="${GALAXIAN_DIR:-$WORK_DIR/dl/galaxian}"
METROID_DIR="${METROID_DIR:-$WORK_DIR/dl/metroid}"
CAMERA_APK="${CAMERA_APK:-$WORK_DIR/extras/Camera-95.apk}"
KEYSTORE="${KEYSTORE:-$WORK_DIR/keys/rro-release.jks}"

TOOLS_DIR="${TOOLS_DIR:-/home/antigravity/tools}"
EXTRACT_EROFS="${EXTRACT_EROFS:-$TOOLS_DIR/erofs/extract.erofs}"
MKFS_EROFS="${MKFS_EROFS:-$TOOLS_DIR/erofs/mkfs.erofs}"
FSCK_EROFS="${FSCK_EROFS:-$TOOLS_DIR/erofs/fsck.erofs}"
PDG="${PDG:-$TOOLS_DIR/payload-dumper-go}"
SECILC="${SECILC:-$TOOLS_DIR/secilc}"
export AAPT2="${AAPT2:-$TOOLS_DIR/aapt2}"

echo "================================================================"
echo " Nothing OS 5.0 Hybrid Port Builder for Xiaomi 14T (degas)"
echo " Base: OS3.0.306.0.WNEEUXM | Donor: Galaxian + Metroid (C5.0)"
echo "================================================================"

mkdir -p "$WORK_DIR"/{base/imgs,base/extracted,galaxian/imgs,galaxian/extracted,metroid/imgs,metroid/extracted,overlays_out,keys,extras} "$OUT_DIR"

# 1. Generate RRO signing keystore if absent
if [ ! -f "$KEYSTORE" ]; then
    keytool -genkeypair -v -keystore "$KEYSTORE" -alias rro \
        -keyalg RSA -keysize 2048 -validity 10000 \
        -storepass nothingdegas -keypass nothingdegas \
        -dname "CN=NothingOS-degas, OU=Port, O=Community, L=EU, S=EU, C=EU"
fi

# 2. Extract base degas partitions if not already extracted
if [ ! -d "$WORK_DIR/base/extracted/vendor" ]; then
    echo "==> Extracting OS3.0.306.0.WNEEUXM payload partitions..."
    "$PDG" -c 8 -p vendor,odm,vbmeta,vbmeta_system,vbmeta_vendor,product \
        -o "$WORK_DIR/base/imgs" "$DEGAS_ZIP"
    for p in vendor odm product; do
        "$EXTRACT_EROFS" -T8 -s -x -i "$WORK_DIR/base/imgs/${p}.img" -o "$WORK_DIR/base/extracted"
    done
fi

# 3. Extract Galaxian donor if not already extracted
if [ ! -d "$WORK_DIR/galaxian/extracted/system" ]; then
    echo "==> Extracting Galaxian_C5.0-261215-1801 logical partitions..."
    cat "$GALAXIAN_DIR"/Galaxian_C5.0-261215-1801-image-logical.tar.zst.* \
        | zstd -dc -T0 \
        | tar -xf - -C "$WORK_DIR/galaxian/imgs" --wildcards '*system.img' '*system_ext.img' '*product.img'
    for p in system system_ext product; do
        "$EXTRACT_EROFS" -T8 -s -x -i "$WORK_DIR/galaxian/imgs/${p}.img" -o "$WORK_DIR/galaxian/extracted"
    done
fi

# 4. Extract Metroid donor if not already extracted
if [ ! -d "$WORK_DIR/metroid/extracted/product" ]; then
    echo "==> Extracting Metroid_C5.0-261127-1550 (Phone 3) product partition..."
    cat "$METROID_DIR"/Metroid_C5.0-261127-1550-image-logical.tar.zst.* \
        | zstd -dc -T0 \
        | tar -xf - -C "$WORK_DIR/metroid/imgs" --wildcards '*product.img'
    "$EXTRACT_EROFS" -T8 -s -x -i "$WORK_DIR/metroid/imgs/product.img" -o "$WORK_DIR/metroid/extracted"
fi

# 5. Build signed degas RRO overlays
"$REPO_DIR/scripts/build_overlays.sh" \
    "$WORK_DIR/galaxian/extracted/system/system/framework/framework-res.apk" \
    "$WORK_DIR/overlays_out" \
    "$KEYSTORE"

# 6. Apply port patches, hybrid apps, props, VINTF & SELinux dedup
python3 "$REPO_DIR/scripts/apply_port.py" \
    "$WORK_DIR/galaxian/extracted" \
    "$WORK_DIR/base/extracted" \
    "$WORK_DIR/metroid/extracted" \
    "$WORK_DIR/overlays_out" \
    "$CAMERA_APK"

# 7. Validate merged Android 17 + degas 34.0 SEPolicy via secilc
if [ -x "$SECILC" ]; then
    echo "==> Validating merged SEPolicy via secilc..."
    CILS=(
        "$WORK_DIR/galaxian/extracted/system/system/etc/selinux/plat_sepolicy.cil"
        "$WORK_DIR/galaxian/extracted/system/system/etc/selinux/mapping/34.0.cil"
        "$WORK_DIR/galaxian/extracted/system/system/etc/selinux/mapping/34.0.compat.cil"
        "$WORK_DIR/galaxian/extracted/system_ext/etc/selinux/system_ext_sepolicy.cil"
        "$WORK_DIR/galaxian/extracted/system_ext/etc/selinux/mapping/34.0.cil"
        "$WORK_DIR/galaxian/extracted/system_ext/etc/selinux/mapping/34.0.compat.cil"
        "$WORK_DIR/galaxian/extracted/product/etc/selinux/product_sepolicy.cil"
        "$WORK_DIR/base/extracted/vendor/etc/selinux/plat_pub_versioned.cil"
        "$WORK_DIR/base/extracted/vendor/etc/selinux/vendor_sepolicy.cil"
        "$WORK_DIR/base/extracted/odm/etc/selinux/odm_sepolicy.cil"
    )
    EXISTING=()
    for f in "${CILS[@]}"; do [ -s "$f" ] && EXISTING+=("$f"); done
    "$SECILC" -m -M true -G -N -c 30 "${EXISTING[@]}" -o "$WORK_DIR/test_sepolicy" -f /dev/null
    rm -f "$WORK_DIR/test_sepolicy"
    echo "    SEPolicy compiled cleanly!"
fi

# 8. Repack EROFS lz4hc images with fresh mtime
TS="$(date +%s)"
echo "==> Repacking EROFS images (timestamp=$TS)..."
"$MKFS_EROFS" -zlz4hc,9 -T "$TS" -U 737521d0-73b1-5777-9a93-00a71f4b78a8 \
    --fs-config-file="$WORK_DIR/galaxian/extracted/config/system_fs_config" \
    --file-contexts="$WORK_DIR/galaxian/extracted/config/system_file_contexts" \
    "$OUT_DIR/system.img" "$WORK_DIR/galaxian/extracted/system"

"$MKFS_EROFS" -zlz4hc,9 -T "$TS" -U 38cd561e-2168-51b9-a048-d2fa8f4ec2c1 \
    --fs-config-file="$WORK_DIR/galaxian/extracted/config/system_ext_fs_config" \
    --file-contexts="$WORK_DIR/galaxian/extracted/config/system_ext_file_contexts" \
    "$OUT_DIR/system_ext.img" "$WORK_DIR/galaxian/extracted/system_ext"

"$MKFS_EROFS" -zlz4hc,9 -T "$TS" -U f2cd9de0-c314-5781-96ba-ea09dcb902de \
    --fs-config-file="$WORK_DIR/galaxian/extracted/config/product_fs_config" \
    --file-contexts="$WORK_DIR/galaxian/extracted/config/product_file_contexts" \
    "$OUT_DIR/product.img" "$WORK_DIR/galaxian/extracted/product"

cp "$WORK_DIR/base/imgs/vbmeta.img" \
   "$WORK_DIR/base/imgs/vbmeta_system.img" \
   "$WORK_DIR/base/imgs/vbmeta_vendor.img" \
   "$REPO_DIR/flash-all.sh" \
   "$REPO_DIR/flash-all.bat" \
   "$OUT_DIR/"

for p in system system_ext product; do
    "$FSCK_EROFS" "$OUT_DIR/${p}.img"
done

(cd "$OUT_DIR" && sha256sum system.img system_ext.img product.img vbmeta.img vbmeta_system.img vbmeta_vendor.img > SHA256SUMS)
echo "==> Build complete! Output ready in $OUT_DIR"

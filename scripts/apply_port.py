#!/usr/bin/env python3
"""
Apply Nothing OS 5.0 Hybrid (Galaxian MediaTek base + Metroid Phone 3 features)
port transformations for Xiaomi 14T (degas, base OS3.0.306.0.WNEEUXM).

Also synchronizes Android EROFS fs_config and file_contexts for every
added/removed file so mkfs.erofs produces exact UID/GID/mode/SELinux labels.
"""
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def rm_path(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def copy_tree(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, symlinks=True)


def compute_degas_feature_diff() -> str:
    """
    Compute custom ro.build.nothing.feature.diff.device.degas bitmask:
      Start from Galaxian (MediaTek Dimensity Nothing OS 5.0) effective mask,
      enable Phone (3) (Metroid) flagship software features,
      disable Galaxian lockscreen ads & incompatible Glyph/WLC hardware bits.
    """
    base = int("0xe24800001004458438124a040106b4247b97ff", 16)
    gal_diff = int("0x56400071704c090ec02cd3813f4d02250c42080", 16)
    eff = base ^ gal_diff

    enable_bits = [
        60,   # NTF_MTK (MediaTek platform!)
        67,   # NTF_PRIVACY_ICON_MICPHONE (Phone 3)
        95,   # NTF_ALL_DAY_AOD (Phone 3 All-Day AOD)
        117,  # NTF_SMART_CELL_WIFI_DATA_SWITCH (Phone 3)
        125,  # NTF_FLIP_TO_RECORD (Phone 3)
        133,  # NTF_SLIDE_CURVE (Phone 3 flagship smooth gesture curve)
        136,  # NTF_DISPLAY_UH_REFRESH (144Hz ultra-high refresh rate UI!)
        139,  # NTF_LINEAR_VIBRATOR (Xiaomi 14T X-axis linear motor)
        142,  # NTF_LAUNCH_ANIMATION_IMPROVE_FEATURE (flagship animations)
        148,  # NTF_AUDIO_STEPLESS_VOLUME (Phone 3)
        153,  # NTF_ESSENTIAL_VOICE (Phone 3)
    ]
    disable_bits = [
        7,    # NTF_CONN_NFC_MUTUAL_WLC (no wireless charging on 14T)
        37,   # NTF_GLYPH_PROGRESS (no Glyph LEDs)
        39,   # NTF_GLYPH_TIMER (no Glyph LEDs)
        43,   # NTF_DISPLAY_LTPO (14T is LTPS 144Hz AMOLED)
        45,   # NTF_GLYPH_DEBUG
        59,   # NTF_QCOM (NOT Qualcomm!)
        130,  # NTF_KEYGUARD_MAGAZINE_ADS (NO lockscreen ads!)
        150,  # NTF_SUPPORT_BACKGROUND_BLUR_LITE (full hardware blur!)
        166,  # NTF_CHARGING_ANIM_LITE (full flagship charging anim!)
        167,  # NTF_STATUSBAR_ICON_ANIM_LITE (full flagship statusbar anim!)
    ]
    for b in enable_bits:
        eff |= (1 << b)
    for b in disable_bits:
        eff &= ~(1 << b)

    degas_diff = eff ^ base
    return f"0x{degas_diff:x}L"


def update_props(prop_path: Path, updates: dict[str, str], append_comment: str) -> None:
    lines = prop_path.read_text().splitlines()
    applied = set()
    out = []
    for line in lines:
        m = re.match(r"^([^#=\s]+)=(.*)$", line)
        if m and m.group(1) in updates:
            key = m.group(1)
            val = updates[key]
            assert len(val) <= 91 or key.startswith("ro."), (
                f"Non-ro prop value exceeds 91 chars: {key}={val}"
            )
            if key not in applied:
                out.append(f"{key}={val}")
                applied.add(key)
            # Drop duplicate older occurrences of updated keys
            continue
        out.append(line)

    remaining = [(k, v) for k, v in updates.items() if k not in applied]
    if remaining:
        out.append("")
        out.append(f"# {append_comment}")
        for k, v in remaining:
            assert len(v) <= 91 or k.startswith("ro."), (
                f"Non-ro prop value exceeds 91 chars: {k}={v}"
            )
            out.append(f"{k}={v}")

    prop_path.write_text("\n".join(out) + "\n")
    fsv = prop_path.with_name(prop_path.name + ".fsv_meta")
    if fsv.exists():
        fsv.unlink()


def dedup_service_contexts(sys_ext_ctx: Path, vendor_ctx: Path) -> int:
    vendor_keys = set()
    for line in vendor_ctx.read_text().splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            vendor_keys.add(s.split()[0])

    out = []
    removed = 0
    for line in sys_ext_ctx.read_text().splitlines():
        s = line.strip()
        if s and not s.startswith("#") and s.split()[0] in vendor_keys:
            removed += 1
            continue
        out.append(line)
    sys_ext_ctx.write_text("\n".join(out) + "\n")
    return removed


def patch_device_compat_matrix(matrix_path: Path) -> int:
    """Make Nothing/NXP/Trustonic/third-party vendor HAL entries explicitly optional."""
    optional_prefixes = (
        "vendor.noth.",
        "com.nothing.",
        "vendor.nxp.",
        "vendor.trustonic.",
        "vendor.tesiai.",
        "vendor.tsa.",
        "vendor.mediatek.hardware.nps.",
        "vendor.mediatek.hardware.neuropilot.",
        "vendor.mediatek.hardware.fm",
        "vendor.mediatek.hardware.hdmi",
        "vendor.mediatek.hardware.hdcpwifidisplay",
        "vendor.mediatek.hardware.touchll",
        "vendor.mediatek.hardware.thp",
        "vendor.mediatek.hardware.vgo",
        "vendor.mediatek.hardware.vpu",
        "vendor.mediatek.hardware.presence",
        "vendor.mediatek.hardware.sfs",
        "vendor.mediatek.hardware.pplagent",
        "vendor.mediatek.hardware.radio_op",
        "vendor.mediatek.hardware.keymanage",
        "vendor.mediatek.hardware.keymaster_attestation",
        "vendor.mediatek.hardware.interfaces_tc1.",
        "vendor.mediatek.hardware.mtkradioex.ntn",
        "vendor.mediatek.hardware.camera.postproc",
        "vendor.mediatek.hardware.camera.uievent",
        "vendor.mediatek.hardware.camera.ccap",
        "vendor.mediatek.hardware.dplanner",
        "vendor.mediatek.hardware.dfps",
        "vendor.mediatek.hardware.nwk_opt",
        "vendor.mediatek.hardware.mbrain",
    )
    tree = ET.parse(matrix_path)
    root = tree.getroot()
    changed = 0
    for hal in root.findall("hal"):
        name = hal.findtext("name") or ""
        if any(name.startswith(p) for p in optional_prefixes):
            if hal.attrib.get("optional") != "true":
                hal.attrib["optional"] = "true"
                changed += 1
    tree.write(matrix_path, encoding="utf-8", xml_declaration=True)
    return changed


def install_xiaomi_product_vintf(degas_base: Path, port_root: Path) -> None:
    """Copy degas Xiaomi product VINTF compatibility matrix with optional=true."""
    src_dir = degas_base / "product/etc/vintf"
    dst_dir = port_root / "product/etc/vintf"
    dst_dir.mkdir(parents=True, exist_ok=True)
    for xml_file in src_dir.glob("*.xml"):
        tree = ET.parse(xml_file)
        root = tree.getroot()
        for hal in root.findall("hal"):
            hal.attrib["optional"] = "true"
        tree.write(dst_dir / xml_file.name, encoding="utf-8", xml_declaration=True)


def sync_erofs_configs(part: str, part_root: Path, cfg_dir: Path) -> None:
    """
    Synchronize <part>_fs_config and <part>_file_contexts with the actual files
    now present under <part_root>.
    Preserves all original entries for untouched paths; adds clean Android entries
    for newly added files/dirs; drops entries for deleted paths.
    """
    fs_cfg_path = cfg_dir / f"{part}_fs_config"
    fc_path = cfg_dir / f"{part}_file_contexts"

    # Load existing fs_config keyed by path
    existing_fs = {}
    for line in fs_cfg_path.read_text().splitlines():
        if not line.strip():
            continue
        key = line.split()[0]
        existing_fs[key] = line

    # Load existing file_contexts keyed by escaped regex path
    existing_fc = {}
    for line in fc_path.read_text().splitlines():
        if not line.strip():
            continue
        parts = line.split()
        existing_fc[parts[0]] = line

    def escape_fc(p: str) -> str:
        return re.sub(r"([.+*?^$()\[\]{}|\\])", r"\\\1", p)

    def default_context(rel_fs: str) -> str:
        # rel_fs begins with "<part>/..."
        if part == "product":
            if "/overlay" in rel_fs:
                return "u:object_r:system_file:s0"
            return "u:object_r:system_file:s0"
        if part == "system_ext":
            return "u:object_r:system_file:s0"
        return "u:object_r:system_file:s0"

    # Preserve root and /lost+found entries from existing configs
    new_fs_lines = []
    new_fc_lines = []
    for root_k in ("/", "/lost+found"):
        if root_k in existing_fs:
            new_fs_lines.append(existing_fs[root_k])
    for root_fc in ("/", r"/lost\+found"):
        if root_fc in existing_fc:
            new_fc_lines.append(existing_fc[root_fc])

    seen_fs = set(k.split()[0] for k in new_fs_lines)
    seen_fc = set(k.split()[0] for k in new_fc_lines)

    for dirpath, dirnames, filenames in os.walk(part_root):
        dirnames.sort()
        filenames.sort()
        dp = Path(dirpath)
        rel = dp.relative_to(part_root)

        entries = []
        if str(rel) != ".":
            entries.append((dp, True))
        for dn in dirnames:
            sub = dp / dn
            if sub.is_symlink():
                entries.append((sub, False))
        for fn in filenames:
            entries.append((dp / fn, False))

        for full_p, is_dir in entries:
            r = full_p.relative_to(part_root).as_posix()
            fs_key = f"/{r}"
            fc_raw = f"/{r}"
            fc_esc = escape_fc(fc_raw)

            if fs_key not in seen_fs:
                if fs_key in existing_fs:
                    new_fs_lines.append(existing_fs[fs_key])
                else:
                    if full_p.is_symlink():
                        new_fs_lines.append(f"{fs_key} 0 0 0644")
                    elif is_dir:
                        new_fs_lines.append(f"{fs_key} 0 0 0755")
                    else:
                        new_fs_lines.append(f"{fs_key} 0 0 0644")
                seen_fs.add(fs_key)

            if fc_esc not in seen_fc:
                if fc_esc in existing_fc:
                    new_fc_lines.append(existing_fc[fc_esc])
                elif fc_raw in existing_fc:
                    new_fc_lines.append(existing_fc[fc_raw])
                else:
                    new_fc_lines.append(f"{fc_esc} {default_context(fs_key)}")
                seen_fc.add(fc_esc)

    fs_cfg_path.write_text("\n".join(new_fs_lines) + "\n")
    fc_path.write_text("\n".join(new_fc_lines) + "\n")
    print(f"  [{part}] synced fs_config ({len(new_fs_lines)} entries), file_contexts ({len(new_fc_lines)} entries)")


def main() -> None:
    if len(sys.argv) != 6:
        sys.exit(
            "Usage: apply_port.py <port_root> <degas_base_extracted> <metroid_extracted> <overlays_out_dir> <camera_apk>"
        )

    port_root = Path(sys.argv[1])
    degas_base = Path(sys.argv[2])
    metroid_root = Path(sys.argv[3])
    overlays_dir = Path(sys.argv[4])
    camera_apk = Path(sys.argv[5])
    repo_dir = Path(__file__).resolve().parent.parent

    sys_dir = port_root / "system/system"
    se_dir = port_root / "system_ext"
    pr_dir = port_root / "product"
    cfg_dir = port_root / "config"

    print("=== [1/8] Removing incompatible / brick-risk / bloat APKs & Galaxian overlays ===")
    remove_list = [
        # Incompatible Nothing Camera
        se_dir / "priv-app/NTCamera",
        se_dir / "etc/permissions/privapp-permissions-NTCamera.xml",
        # Brick-risk Galaxian OTA updater
        se_dir / "priv-app/NothingOfflineOtaUpdate",
        se_dir / "etc/permissions/com.nothing.OfflineOTAUpgradeApp.xml",
        # No physical Glyph LEDs on Xiaomi 14T
        se_dir / "etc/permissions/com.nothing.feature.glyph.xml",
        # Japanese FeliCa bloat
        pr_dir / "app/MobileFeliCaClient",
        pr_dir / "app/MobileFeliCaMenuMainApp",
        pr_dir / "app/MobileFeliCaSettingApp",
        pr_dir / "app/MobileFeliCaWebPluginBoot",
        # Galaxian device-specific overlays (replaced by degas overlays)
        pr_dir / "overlay/FrameworksResCommon_Sys_Galaxian.apk",
        pr_dir / "overlay/FrameworksResCommon_Sys_Galaxian_EEA.apk",
        pr_dir / "overlay/FrameworksResCommon_Sys_Galaxian_IND.apk",
        pr_dir / "overlay/FrameworksResCommon_Sys_Galaxian_JPN.apk",
        pr_dir / "overlay/FrameworksResCommon_Sys_Galaxian_ROW.apk",
        pr_dir / "overlay/FrameworksResCommon_Sys_Galaxian_TUR.apk",
        pr_dir / "overlay/SystemUI_Galaxian.apk",
        pr_dir / "overlay/SystemUI_Galaxian_IND.apk",
        pr_dir / "overlay/EssentialSpace_Galaxian.apk",
        pr_dir / "overlay/CIT_Galaxian.apk",
    ]
    for p in remove_list:
        if p.exists():
            rm_path(p)
            print(f"  Removed: {p.relative_to(port_root)}")

    # Clean com.nothing.camera from seapp_contexts and hiddenapi allowlist
    seapp = se_dir / "etc/selinux/system_ext_seapp_contexts"
    if seapp.exists():
        lines = [l for l in seapp.read_text().splitlines() if "com.nothing.camera" not in l]
        seapp.write_text("\n".join(lines) + "\n")
    hiddenapi = sys_dir / "etc/sysconfig/nothing-hiddenapi-package-allowlist.xml"
    if hiddenapi.exists():
        lines = [l for l in hiddenapi.read_text().splitlines() if "com.nothing.camera" not in l]
        hiddenapi.write_text("\n".join(lines) + "\n")

    print("=== [2/8] Transplanting Phone (3) (Metroid) flagship apps & configs ===")
    copy_tree(metroid_root / "product/app/EssentialApps", pr_dir / "app/EssentialApps")
    shutil.copy2(
        metroid_root / "product/etc/sysconfig/com.nothing.essentialapps.xml",
        pr_dir / "etc/sysconfig/com.nothing.essentialapps.xml",
    )
    copy_tree(metroid_root / "product/priv-app/AICorePrebuilt", pr_dir / "priv-app/AICorePrebuilt")
    print("  Installed Phone (3): EssentialApps + AICorePrebuilt + sysconfig")

    print("=== [3/8] Installing clean Camera2 fallback (GrapheneOS Camera v95) ===")
    cam_dir = pr_dir / "app/GrapheneCamera"
    cam_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(camera_apk, cam_dir / "GrapheneCamera.apk")
    print("  Installed product/app/GrapheneCamera/GrapheneCamera.apk")

    print("=== [4/8] Installing Xiaomi 14T (degas) displayconfig & compiled RRO overlays ===")
    disp_dst = pr_dir / "etc/displayconfig"
    disp_dst.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        degas_base / "product/etc/displayconfig/display_id_4627039422300187648.xml",
        disp_dst / "display_id_4627039422300187648.xml",
    )
    for rro in sorted(overlays_dir.glob("*.apk")):
        shutil.copy2(rro, pr_dir / "overlay" / rro.name)
        print(f"  Installed overlay: product/overlay/{rro.name}")

    print("=== [5/8] Patching Android 17 libvibratorservice.so for Xiaomi 14T linear motor ===")
    subprocess.check_call([
        sys.executable,
        str(repo_dir / "scripts/patch_vibrator.py"),
        str(sys_dir / "lib64/libvibratorservice.so"),
        str(sys_dir / "etc/vintf/compatibility_matrix.8.xml"),
    ])

    print("=== [6/8] Cleaning SELinux service_contexts overlaps & VINTF matrices ===")
    dedup_n = dedup_service_contexts(
        se_dir / "etc/selinux/system_ext_service_contexts",
        degas_base / "vendor/etc/selinux/vendor_service_contexts",
    )
    print(f"  Deduplicated {dedup_n} overlapping MediaTek radio entries in system_ext_service_contexts")
    opt_n = patch_device_compat_matrix(sys_dir / "etc/vintf/compatibility_matrix.device.xml")
    print(f"  Marked {opt_n} non-degas vendor HAL entries optional in compatibility_matrix.device.xml")
    install_xiaomi_product_vintf(degas_base, port_root)
    print("  Installed optional Xiaomi vendor VINTF compatibility matrix in product/etc/vintf/")

    print("=== [7/8] Configuring Nothing OS 5.0 Hybrid Phone (3) feature mask & degas smoothness props ===")
    degas_feat_diff = compute_degas_feature_diff()
    print(f"  Computed ro.build.nothing.feature.diff.device.degas={degas_feat_diff}")

    update_props(
        sys_dir / "build.prop",
        {
            "ro.build.nothing.feature.diff.device.degas": degas_feat_diff,
            "ro.build.nothing.feature.diff.device.mssi_64_64only_ww_armv82": degas_feat_diff,
            "ro.build.nothing.feature.diff.product.degas_eea": "0x8000000000000000000000L",
            "ro.build.nothing.feature.diff.product.degas": "0x8000000000000000000000L",
            "ro.product.cpu_info": "MediaTek Dimensity 8300-Ultra",
            "ro.build.display.id": "NothingOS-5.0-degas-OS3.0.306-Hybrid",
            # Degas stock SurfaceFlinger & HWUI zero-lag tuning (144Hz Dimensity 8300-Ultra)
            "debug.sf.early.app.duration": "10000000",
            "debug.sf.early.sf.duration": "13800000",
            "debug.sf.earlyGl.app.duration": "10000000",
            "debug.sf.earlyGl.sf.duration": "13800000",
            "debug.sf.late.app.duration": "10000000",
            "debug.sf.late.sf.duration": "13800000",
            "debug.sf.hwc.min.duration": "23000000",
            "debug.sf.enable_gl_backpressure": "0",
            "debug.sf.predict_hwc_composition_strategy": "0",
            "debug.sf.use_phase_offsets_as_durations": "1",
            "debug.sf.treat_170m_as_sRGB": "1",
            "ro.surface_flinger.supports_background_blur": "1",
            "ro.surface_flinger.ignore_hdr_camera_layers": "true",
            "ro.mtk_perf_fast_start_win": "1",
            "ro.hwui.max_texture_allocation_size": "209715200",
            "ro.audio.flinger_standbytime_ms": "2000",
            "ro.audio.usb.period_us": "16000",
            "persist.mtk_telecom_max_ringingcall_number": "1",
            "persist.vendor.mtk_rtt_support": "1",
        },
        "NothingOS 5.0 Hybrid Port for Xiaomi 14T (degas / OS3.0.306.0.WNEEUXM)",
    )

    update_props(
        se_dir / "etc/build.prop",
        {
            "ro.control_privapp_permissions": "log",
            "persist.bluetooth.a2dp_offload.coex_buf_count": "3",
            "persist.bluetooth.a2dp_offload.disabled": "false",
            "ro.vendor.mtk_cta_set": "1",
            "ro.vendor.mtk_gwsd_support": "1",
            "ro.vendor.vodata_support": "1",
            "media.stagefright.thumbnail.prefer_hw_codecs": "true",
        },
        "NothingOS 5.0 Hybrid Port for Xiaomi 14T (degas)",
    )

    update_props(
        pr_dir / "etc/build.prop",
        {
            "ro.build.display.id": "NothingOS-5.0-degas-OS3.0.306-Hybrid",
            "ro.product.cpu_info": "MediaTek Dimensity 8300-Ultra",
            "ro.sf.lcd_density": "480",
            "ro.com.google.lens.oem_camera_package": "app.grapheneos.camera",
            "vendor.camera.aux.packagelist": "app.grapheneos.camera,com.android.camera,org.codeaurora.snapcam,com.agc.gcam92",
            "persist.sys.fuse.passthrough.enable": "true",
            "persist.fsck.disable_linear_lookup": "on",
            # Disable background telemetry / minidump upload spam
            "persist.service.uploadlog.enable": "0",
            "persist.sys.minidump.upload_allow": "false",
            "persist.sys.sltntc.enable": "0",
        },
        "NothingOS 5.0 Hybrid Port for Xiaomi 14T (degas)",
    )

    print("=== [8/8] Synchronizing EROFS fs_config & file_contexts ===")
    sync_erofs_configs("system", port_root / "system", cfg_dir)
    sync_erofs_configs("system_ext", port_root / "system_ext", cfg_dir)
    sync_erofs_configs("product", port_root / "product", cfg_dir)
    print("=== PORT TRANSFORMATIONS COMPLETE ===")


if __name__ == "__main__":
    main()

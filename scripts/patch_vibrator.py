#!/usr/bin/env python3
"""
Patch Android 17 Nothing OS 5.0 libvibratorservice.so and compatibility_matrix.8.xml
so VibratorManagerService natively connects to Xiaomi 14T (degas) stock ODM HAL:
  android.hardware.vibrator.IVibrator/vibratorfeature
"""
import struct
import sys
import subprocess
from pathlib import Path
import xml.etree.ElementTree as ET


def encode_adr(rd: int, pc: int, target: int) -> bytes:
    """Encode ARM64 ADR X<rd>, <target> at address <pc>."""
    imm = target - pc
    assert -(1 << 20) <= imm < (1 << 20), f"ADR offset out of range: {imm}"
    imm21 = imm & ((1 << 21) - 1)
    immlo = imm21 & 0x3
    immhi = (imm21 >> 2) & 0x7FFFF
    insn = (0 << 31) | (immlo << 29) | (0b10000 << 24) | (immhi << 5) | (rd & 0x1F)
    return struct.pack("<I", insn)


def patch_libvibratorservice(so_path: Path) -> None:
    data = bytearray(so_path.read_bytes())

    # Verify exact Galaxian C5.0-261215-1801 offsets before patching
    off_default = 0x6D26
    off_assert = 0x6E21
    off_target = 0x6E35  # Inside assertion path string after "binder_auto_utils.h\0"
    pc_connect = 0xE454
    pc_reconnect = 0xECD4

    assert data[off_default:off_default + 9] == b"/default\x00", (
        f"Unexpected string at 0x6d26: {data[off_default:off_default + 16]!r}"
    )
    expected_assert = b"frameworks/native/libs/binder/ndk/include_cpp/android/binder_auto_utils.h\x00"
    assert data[off_assert:off_assert + len(expected_assert)] == expected_assert, (
        "Unexpected assertion string at 0x6e21"
    )
    assert bytes(data[pc_connect:pc_connect + 4]) == encode_adr(1, pc_connect, off_default), (
        f"Unexpected instruction at 0xe454: {data[pc_connect:pc_connect + 4].hex()}"
    )
    assert bytes(data[pc_reconnect:pc_reconnect + 4]) == encode_adr(1, pc_reconnect, off_default), (
        f"Unexpected instruction at 0xecd4: {data[pc_reconnect:pc_reconnect + 4].hex()}"
    )

    # Write shortened filename + "/vibratorfeature\0" into the same .rodata slot
    replacement = b"binder_auto_utils.h\x00/vibratorfeature\x00"
    assert len(replacement) <= len(expected_assert)
    assert off_assert + len(b"binder_auto_utils.h\x00") == off_target
    data[off_assert:off_assert + len(replacement)] = replacement
    # Zero remaining slack bytes cleanly
    for i in range(off_assert + len(replacement), off_assert + len(expected_assert)):
        data[i] = 0

    # Patch both IVibrator connectHal() and HalController::tryReconnect() ADR instructions
    data[pc_connect:pc_connect + 4] = encode_adr(1, pc_connect, off_target)
    data[pc_reconnect:pc_reconnect + 4] = encode_adr(1, pc_reconnect, off_target)

    so_path.write_bytes(data)

    # Remove stale fs-verity metadata if present
    fsv = so_path.with_name(so_path.name + ".fsv_meta")
    if fsv.exists():
        fsv.unlink()

    # Verify patched instructions via aarch64 objdump if available
    try:
        out = subprocess.check_output(
            ["aarch64-linux-gnu-objdump", "-d", str(so_path)], text=True
        )
        for pc in ("e454:", "ecd4:"):
            lines = [l.strip() for l in out.splitlines() if pc in l]
            assert any("adr\tx1, 6e35" in l or "adr x1, 6e35" in l for l in lines), (
                f"Disassembly check failed for {pc}: {lines}"
            )
            print(f"  [VERIFIED] {lines[0]}")
    except FileNotFoundError:
        pass
    print(f"  [OK] Patched {so_path} -> IVibrator/vibratorfeature @ 0x{off_target:x}")


def patch_compat_matrix(matrix_path: Path) -> None:
    text = matrix_path.read_text()
    if "<instance>vibratorfeature</instance>" in text:
        print(f"  [SKIP] {matrix_path} already has vibratorfeature")
        return

    target_block = """    <hal format="aidl">
        <name>android.hardware.vibrator</name>
        <version>1-2</version>
        <interface>
            <name>IVibrator</name>
            <instance>default</instance>
        </interface>
    </hal>"""
    replacement_block = """    <hal format="aidl" optional="true">
        <name>android.hardware.vibrator</name>
        <version>1-2</version>
        <interface>
            <name>IVibrator</name>
            <instance>default</instance>
            <instance>vibratorfeature</instance>
        </interface>
    </hal>"""
    assert target_block in text, f"Expected vibrator HAL block not found in {matrix_path}"
    text = text.replace(target_block, replacement_block, 1)
    ET.fromstring(text)  # Validate XML syntax
    matrix_path.write_text(text)
    print(f"  [OK] Added <instance>vibratorfeature</instance> to {matrix_path}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: patch_vibrator.py <libvibratorservice.so> <compatibility_matrix.8.xml>")
    patch_libvibratorservice(Path(sys.argv[1]))
    patch_compat_matrix(Path(sys.argv[2]))

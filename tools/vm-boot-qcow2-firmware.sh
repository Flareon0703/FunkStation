#!/bin/bash
# Boot the release qcow2 in QEMU (TCG) through normal x86 firmware, snapshot mode.
# Modes:
#   bios (default) - QEMU default SeaBIOS; the disk boots from its own boot sector
#                    and /boot/syslinux.cfg.
#   uefi           - OVMF 4 MB pflash pair: read-only code + writable vars copied
#                    fresh from a matched vars template before each run. The
#                    tested pair is Debian ovmf 2025.02 (OVMF_CODE_4M.fd,
#                    OVMF_VARS_4M.fd, 540,672 bytes). QEMU 11.2.0's Windows
#                    installer has no x86 vars template.
# The display uses virtio-vga-gl + egl-headless: Batocera's Wayland compositor
# (labwc) needs an EGL renderer; a non-GL virtio-vga only shows the boot splash.
# Expects the Alpha work layout: $T/qemu/qemu-system-x86_64.exe (QEMU 11.2.0
# Windows build) and the release qcow2 in $T.
# Usage: bash tools/vm-boot-qcow2-firmware.sh [bios|uefi]
# Env: T (work dir, default /tmp/fs-build), IMG, OVMF_CODE, OVMF_VARS
set -u
MODE="${1:-bios}"
T="${T:-/tmp/fs-build}"
IMG="${IMG:-$T/funkstation-alpha-v0.1.0.qcow2}"
OVMF_CODE="${OVMF_CODE:-$T/deb-ovmf-code.fd}"
OVMF_VARS="${OVMF_VARS:-$T/deb-ovmf-vars.fd}"
wpath() { cygpath -w "$1" 2>/dev/null || echo "$1"; }
cd "$T" || exit 1

[ -f "$IMG" ] || { echo "missing image: $IMG" >&2; exit 1; }
WIMG=$(wpath "$IMG")
PFLASH=()
case "$MODE" in
  bios)
    TAG=bios
    ;;
  uefi)
    TAG=uefi
    for f in "$OVMF_CODE" "$OVMF_VARS"; do
      [ -f "$f" ] || { echo "missing OVMF file: $f" >&2; exit 1; }
    done
    cp -f "$OVMF_VARS" "$T/uefi-vars.fd" || exit 1
    PFLASH=(-drive "if=pflash,format=raw,unit=0,readonly=on,file=$(wpath "$OVMF_CODE")"
            -drive "if=pflash,format=raw,unit=1,file=$(wpath "$T/uefi-vars.fd")")
    ;;
  *)
    echo "usage: $0 [bios|uefi]" >&2
    exit 2
    ;;
esac

rm -f "serial-$TAG.log" "vm-$TAG-run.log" "vm-$TAG-exit.txt"
"$T/qemu/qemu-system-x86_64.exe" \
  -name "funkstation-$TAG-check" \
  -machine q35 -accel tcg,thread=multi,tb-size=512 -cpu max -smp 2 -m 3072 -rtc base=utc \
  "${PFLASH[@]}" \
  -drive "file=$WIMG,format=qcow2,if=virtio,index=0,cache=writeback,aio=threads,snapshot=on" \
  -device virtio-vga-gl,xres=1280,yres=720 -display egl-headless \
  -netdev "user,id=n0,hostfwd=tcp:127.0.0.1:2222-:22" -device e1000e,netdev=n0 \
  -qmp tcp:127.0.0.1:4444,server=on,wait=off \
  -serial "file:$(wpath "$T/serial-$TAG.log")" -L "$(wpath "$T/qemu/share")" \
  > "$T/vm-$TAG-run.log" 2>&1
echo $? > "$T/vm-$TAG-exit.txt"

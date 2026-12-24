#!/bin/bash
# Boot the release qcow2 in QEMU (TCG) with -snapshot, so the release file is not modified.
# Uses the same kernel/initrd boot method as the Alpha VM test.
T=/tmp/fs-build
WT=$(cygpath -w "$T")
cd "$T" || exit 1
rm -f serial-qcow2.log vm-qcow2.log
exec "$T/qemu/qemu-system-x86_64.exe" \
  -name funkstation-release-check \
  -machine pc -accel tcg,thread=multi,tb-size=512 -cpu max -smp 2 -m 3072 -rtc base=utc \
  -kernel "$WT\\boot\\vmlinuz" -initrd "$WT\\initrd-poc.gz" \
  -append "label=BATOCERA console=ttyS0,115200 console=tty3 loglevel=7 vt.global_cursor_default=0" \
  -drive "file=$WT\\funkstation-alpha-v0.1.0.qcow2,format=qcow2,if=ide,index=0,cache=writeback,aio=threads,snapshot=on" \
  -device virtio-vga-gl,xres=1280,yres=720 -display egl-headless \
  -netdev "user,id=n0,hostfwd=tcp:127.0.0.1:2222-:22" -device e1000,netdev=n0 \
  -qmp tcp:127.0.0.1:4444,server=on,wait=off \
  -serial "file:$WT\\serial-qcow2.log" -L "$WT\\qemu\\share"

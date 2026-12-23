#!/bin/bash
# Deploy the FunkStation application folder to the running test VM.
# Usage: tools/vm-deploy.sh [--skip-restart]
# Requires the QEMU test VM from /tmp/fs-build (vmssh.sh / vmscp.sh).
set -eu
HERE=$(cd "$(dirname "$0")/.." && pwd)
VM=${FS_VM_DIR:-/tmp/fs-build}
SKIP_RESTART=0
[ "${1:-}" = "--skip-restart" ] && SKIP_RESTART=1
TAR="$VM/fs-app.tar.gz"

echo "[1/5] packing app"
tar -C "$HERE/funkstation" \
    --exclude='vendor/*.whl' --exclude='__pycache__' --exclude='*.pyc' \
    --exclude='vendor/site-packages/pygame/tests' --exclude='vendor/site-packages/pygame/docs' \
    -czf "$TAR" .

echo "[2/5] copying to VM"
VMSSH_TIMEOUT=180 "$VM/vmscp.sh" "$TAR" root@127.0.0.1:/tmp/fs-app.tar.gz

echo "[3/5] installing"
VMSSH_TIMEOUT=120 "$VM/vmssh.sh" 'set -e
ROOT=/userdata/funkstation
mkdir -p "$ROOT" "$ROOT/desktop" "$ROOT/desktop/logs" "$ROOT/music/library" "$ROOT/logs" "$ROOT/bin"
tar -xzf /tmp/fs-app.tar.gz -C "$ROOT"
rm -f /tmp/fs-app.tar.gz
chmod +x "$ROOT/bin/funkstation" "$ROOT/bin/fs-engine" "$ROOT/bin/fs-f1.sh" "$ROOT/bin/fs-boot.sh"
cp "$ROOT/scripts/desktop/fs-desktop-launch.sh" "$ROOT/scripts/desktop/fs-desktop-exit.sh" "$ROOT/scripts/desktop/fs-desktop-install.sh" "$ROOT/scripts/desktop/fs-desktop-enter.py" "$ROOT/desktop/"
chmod +x "$ROOT/desktop/"*.sh "$ROOT/desktop/fs-desktop-enter.py"
cp -f "$ROOT/builtin-music/neon-circuit.wav" "$ROOT/music/library/neon-circuit.wav"
mkdir -p /userdata/splash
cp -f "$ROOT/splash/splash.mp4" /userdata/splash/splash.mp4
cp -f "$ROOT/splash/boot-logo.png" /userdata/splash/boot-logo.png
if [ -f /usr/bin/filemanagerlauncher ] && [ ! -f "$ROOT/bin/filemanagerlauncher.orig" ]; then
  cp -f /usr/bin/filemanagerlauncher "$ROOT/bin/filemanagerlauncher.orig"
fi
cat > /userdata/system/custom.sh <<EOF
#!/bin/bash
# FunkStation boot hook.
/userdata/funkstation/bin/fs-boot.sh
EOF
chmod +x /userdata/system/custom.sh
echo installed
'

echo "[4/5] first run"
VMSSH_TIMEOUT=120 "$VM/vmssh.sh" 'export FUNKSTATION_ROOT=/userdata/funkstation FUNKSTATION_APP=/userdata/funkstation
/userdata/funkstation/bin/funkstation first-run
/userdata/funkstation/bin/funkstation status
ls /userdata/roms /userdata/system/configs/emulationstation /userdata/themes 2>&1 | head -40
'

if [ "$SKIP_RESTART" = "0" ]; then
    echo "[5/5] restarting EmulationStation"
    VMSSH_TIMEOUT=60 "$VM/vmssh.sh" 'nohup /usr/bin/batocera-es-swissknife --restart >/tmp/es-restart.log 2>&1 & sleep 2; echo requested' || true
else
    echo "[5/5] restart skipped"
fi
echo "deploy done"

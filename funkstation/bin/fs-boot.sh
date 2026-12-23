#!/bin/bash
# FunkStation boot hook. Called from /userdata/system/custom.sh at boot.
#  - Redirects F1 (filemanagerlauncher) to Desktop Mode when installed.
#  - Runs first-run or a quick sync so EmulationStation sees the FunkStation
#    carousel, gamelists and theme.
#  - Starts the menu music daemon (mpv) when available.
# Never deletes user data. Logs to <data-root>/logs/boot.log.
ROOT="${FUNKSTATION_ROOT:-/userdata/funkstation}"
APP="${FUNKSTATION_APP:-$ROOT}"
BIN="$APP/bin/funkstation"
LOG="$ROOT/logs/boot.log"
mkdir -p "$ROOT/logs" 2>/dev/null
exec >> "$LOG" 2>&1
echo "== $(date) fs-boot start"

# F1 dispatcher: redirect F1 to Desktop Mode when the rootfs is installed,
# otherwise fall back to Batocera's original file manager launcher.
if [ -f "$APP/bin/fs-f1.sh" ] && [ -f "$APP/bin/filemanagerlauncher.orig" ] && [ -f /usr/bin/filemanagerlauncher ]; then
    if ! grep -q "FunkStation F1 dispatcher" /usr/bin/filemanagerlauncher 2>/dev/null; then
        mount --bind "$APP/bin/fs-f1.sh" /usr/bin/filemanagerlauncher && echo "F1 dispatcher mounted" || echo "F1 dispatcher bind mount failed"
    fi
fi

SYS_CFG="$ROOT/../system/configs/emulationstation/es_systems_custom.cfg"
before=$(md5sum "$SYS_CFG" 2>/dev/null | cut -d' ' -f1)
if [ -x "$BIN" ]; then
    if [ -f "$ROOT/settings/theme.json" ]; then
        "$BIN" sync || echo "funkstation sync failed"
    else
        "$BIN" first-run || echo "funkstation first-run failed"
    fi
fi
after=$(md5sum "$SYS_CFG" 2>/dev/null | cut -d' ' -f1)
if [ "$before" != "$after" ] && pgrep -f emulationstation >/dev/null 2>&1; then
    echo "system list changed and EmulationStation is running: requesting restart"
    /usr/bin/batocera-es-swissknife --restart >/dev/null 2>&1 &
fi

# Menu music daemon (mpv-backed). Fails quietly when audio is unavailable.
if [ -x "$BIN" ]; then
    "$BIN" music start >/dev/null 2>&1 || true
fi
echo "== $(date) fs-boot done"
exit 0

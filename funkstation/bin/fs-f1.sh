#!/bin/bash
# FunkStation F1 dispatcher.
# At boot this script is bind-mounted over /usr/bin/filemanagerlauncher.
# If Desktop Mode (KDE Plasma rootfs) is installed, F1 opens Desktop Mode.
# Otherwise F1 keeps Batocera's original behaviour (the file manager).
ROOT="${FUNKSTATION_ROOT:-/userdata/funkstation}"
APP="${FUNKSTATION_APP:-$ROOT}"

if [ -x "$ROOT/desktop/rootfs/usr/bin/startplasma-wayland" ] && [ -f "$ROOT/desktop/fs-desktop-launch.sh" ]; then
    exec /bin/bash "$ROOT/desktop/fs-desktop-launch.sh"
fi
if [ -x "$ROOT/bin/filemanagerlauncher.orig" ]; then
    exec "$ROOT/bin/filemanagerlauncher.orig" "$@"
fi
exec /usr/bin/pcmanfm /userdata/system >/dev/null 2>&1

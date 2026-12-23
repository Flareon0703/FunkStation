#!/bin/bash
# FunkStation PoC: start KDE Plasma (Arch rootfs) as a fullscreen nested KWin
# window inside Batocera's labwc. Returns when Plasma exits, giving Gaming
# Mode (EmulationStation) control again.
#
# Run as root inside Batocera. F1 in EmulationStation calls
# /usr/bin/filemanagerlauncher; the PoC can bind-mount this script over that
# file (see README) so F1 opens the desktop without a reboot.
set -u

base=/userdata/funkstation/desktop
root="$base/rootfs"
nsfile=/run/fs-desktop.mntns
log="$base/logs/desktop.log"
mkdir -p "$base/logs"
exec >> "$log" 2>&1
echo "== $(date) desktop launch requested"

if [ ! -x "$root/usr/bin/startplasma-wayland" ]; then
    echo "rootfs is not built: $root/usr/bin/startplasma-wayland missing"
    exit 1
fi
if ! pgrep -x labwc >/dev/null || [ ! -S /run/wayland-0 ]; then
    echo "Gaming Mode's labwc compositor is not running"
    exit 1
fi
if pgrep -f '^/usr/bin/startplasma-waylan[d]' >/dev/null; then
    echo "Plasma is already running"
    exit 0
fi

# Fullscreen rule for KWin's nested window. Batocera regenerates rc.xml at
# boot, so add the rule on launch when it is missing.
rc=/userdata/system/.config/labwc/rc.xml
if [ -f "$rc" ] && ! grep -q 'KDE Wayland Compositor\*' "$rc"; then
    python3 - "$rc" <<'PY'
import sys
import xml.etree.ElementTree as ET
path = sys.argv[1]
tree = ET.parse(path)
root = tree.getroot()
rules = root.find("windowRules")
if rules is None:
    rules = ET.SubElement(root, "windowRules")
rule = ET.SubElement(rules, "windowRule", {
    "title": "KDE Wayland Compositor*",
    "serverDecoration": "no",
})
ET.SubElement(rule, "action", {"name": "ToggleFullscreen"})
ET.indent(tree, space="  ")
tree.write(path, encoding="utf-8", xml_declaration=True)
PY
    LABWC_PID=$(pgrep -o -x labwc) labwc --reconfigure 2>/dev/null || true
fi

cp -L /etc/resolv.conf "$root/etc/resolv.conf"
chmod 0777 /run/wayland-0 2>/dev/null
[ -S /run/pipewire-0 ] && chmod 0777 /run/pipewire-0
[ -S /run/pulse/native ] && { chmod 0711 /run/pulse; chmod 0777 /run/pulse/native; }

mkdir -p "$root/run/user/1000"
chmod 0755 "$root/run/user"
chown 1000:1000 "$root/run/user/1000"
chmod 0700 "$root/run/user/1000"
rm -f "$nsfile"

[ -x /usr/bin/batocera-mouse ] && batocera-mouse show

python3 "$base/fs-desktop-enter.py" "$root" "$nsfile" \
    /usr/bin/runuser -u funkstation -- /usr/bin/env -i \
    HOME=/home/funkstation USER=funkstation LOGNAME=funkstation SHELL=/bin/bash \
    PATH=/usr/local/bin:/usr/bin LANG=C.UTF-8 \
    XDG_RUNTIME_DIR=/run/user/1000 XDG_SESSION_TYPE=wayland \
    XDG_CURRENT_DESKTOP=KDE XDG_DATA_DIRS=/usr/local/share:/usr/share \
    WAYLAND_DISPLAY=/host-run/wayland-0 \
    PIPEWIRE_REMOTE=/host-run/pipewire-0 PULSE_SERVER=unix:/host-run/pulse/native \
    /usr/bin/dbus-run-session /usr/bin/startplasma-wayland
status=$?
echo "== $(date) startplasma-wayland exited ($status)"

# Stop anything still running in the container's mount namespace.
ns=$(cat "$nsfile" 2>/dev/null || true)
if [ -n "$ns" ]; then
    in_container() {
        for pid in $(ls /proc | grep -E '^[0-9]+$'); do
            [ "$(readlink "/proc/$pid/ns/mnt" 2>/dev/null)" = "$ns" ] && echo "$pid"
        done
    }
    for sig in TERM KILL; do
        pids=$(in_container)
        [ -n "$pids" ] || break
        kill -"$sig" $pids 2>/dev/null
        sleep 2
    done
fi
rm -f "$nsfile"
[ -x /usr/bin/batocera-mouse ] && batocera-mouse hide
echo "== $(date) desktop launcher done"

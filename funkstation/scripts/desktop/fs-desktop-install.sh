#!/bin/bash
# FunkStation Desktop Mode installer: builds an Arch Linux + KDE Plasma rootfs
# inside the persistent data store. Run as root on FunkStation (Batocera) with
# internet access:  funkstation desktop install
#
# Layout: /userdata/funkstation/desktop/rootfs (Arch), desktop user uid 1000.
# Free and open source only; no account, key or payment is needed.
set -euo pipefail

ROOT="${FUNKSTATION_ROOT:-/userdata/funkstation}"
base="$ROOT/desktop"
root="$base/rootfs"
log="$base/logs/build.log"
mkdir -p "$base/logs"
exec > >(tee -a "$log") 2>&1
echo "== $(date) building KDE Plasma Desktop Mode rootfs"

if [ "$(id -u)" != "0" ]; then
    echo "Desktop Mode install must run as root (run it on FunkStation, not on the host)."
    exit 1
fi

if [ ! -x "$root/usr/bin/pacman" ]; then
    echo "Downloading Arch Linux bootstrap..."
    curl -fL --retry 3 --connect-timeout 20 -o "$base/bootstrap.tar.zst" \
        https://geo.mirror.pkgbuild.com/iso/latest/archlinux-bootstrap-x86_64.tar.zst
    rm -rf "$base/root.x86_64" "$root"
    tar --zstd -xf "$base/bootstrap.tar.zst" -C "$base" --numeric-owner
    mv "$base/root.x86_64" "$root"
    rm -f "$base/bootstrap.tar.zst" "$base/pkglist.x86_64.txt" "$base/version"
fi

mounted() { awk -v m="$1" '$2==m {f=1} END {exit !f}' /proc/mounts; }
cleanup() {
    for _ in 1 2 3 4 5; do
        mounts=$(awk -v r="$root" 'index($2, r)==1 {print $2}' /proc/mounts | sort -r)
        [ -z "$mounts" ] && break
        for m in $mounts; do umount -l "$m" 2>/dev/null || true; done
    done
}
trap cleanup EXIT
mounted "$root" || mount --bind "$root" "$root"
bind() { mounted "$2" || { mkdir -p "$2"; mount --rbind "$1" "$2"; mount --make-rslave "$2"; }; }
bind /dev "$root/dev"
bind /sys "$root/sys"
mounted "$root/proc" || mount -t proc proc "$root/proc"
cp -L /etc/resolv.conf "$root/etc/resolv.conf" 2>/dev/null || true

# Mirror, parallel downloads, and no download sandbox (Batocera's kernel has
# no Landlock; same settings as the verified FunkStation PoC).
grep -q '^Server' "$root/etc/pacman.d/mirrorlist" || \
    echo 'Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch' >> "$root/etc/pacman.d/mirrorlist"
sed -i 's/^#ParallelDownloads/ParallelDownloads/; s/^CheckSpace/#CheckSpace/' "$root/etc/pacman.conf"
grep -q '^DisableSandbox' "$root/etc/pacman.conf" || sed -i '/^\[options\]/a DisableSandbox' "$root/etc/pacman.conf"

# Skip docs, man pages and non-English translations (saves several hundred MB).
sed -i '/^# FS desktop: start/,/^# FS desktop: end/d' "$root/etc/pacman.conf"
sed -i '/^\[options\]/a # FS desktop: start\nNoExtract = usr/share/doc/* usr/share/man/* usr/share/info/* usr/share/help/* usr/share/gtk-doc/*\nNoExtract = usr/share/locale/* !usr/share/locale/locale.alias !usr/share/locale/en/* !usr/share/locale/en_*\n# FS desktop: end' "$root/etc/pacman.conf"

inroot() { chroot "$root" /usr/bin/env -i HOME=/root TERM=xterm PATH=/usr/bin:/usr/sbin "$@"; }
if [ ! -f "$root/etc/pacman.d/gnupg/pubring.gpg" ] && [ ! -f "$root/etc/pacman.d/gnupg/pubring.kbx" ]; then
    inroot pacman-key --init
    inroot pacman-key --populate archlinux
fi

echo "Installing KDE Plasma and desktop applications..."
# Plasma, KWin, default apps (Dolphin file manager, Konsole terminal, Falkon
# browser), network/display/audio settings, system settings, fonts and Mesa.
inroot pacman -Syu --noconfirm --needed \
    plasma-desktop kwin plasma-workspace breeze breeze-gtk konsole dolphin falkon \
    plasma-nm kscreen plasma-pa systemsettings powerdevil kio-extras xdg-utils \
    mesa ttf-dejavu
inroot pacman -Scc --noconfirm >/dev/null 2>&1 || true
rm -rf "$root/var/cache/pacman/pkg/"*

# Locale: C.UTF-8 is built into glibc; no locale-gen needed.
# Desktop user, uid 1000. KDE refuses to run as root.
if ! inroot id funkstation >/dev/null 2>&1; then
    inroot useradd -m -u 1000 -G video,audio,input -s /bin/bash funkstation
fi
rm -f "$root/etc/sudoers.d/wheel"
inroot gpasswd -d funkstation wheel >/dev/null 2>&1 || true
inroot passwd -d funkstation >/dev/null 2>&1 || true
mkdir -p "$root/run/user/1000"
chmod 0755 "$root/run/user"
chown 1000:1000 "$root/run/user/1000"
chmod 0700 "$root/run/user/1000"

# PAM service used by KScreenLocker; without it unlock always fails.
[ -f "$root/etc/pam.d/kde" ] || printf '#%%PAM-1.0\nauth     include system-login\naccount  include system-login\npassword include system-login\nsession  include system-login\n' > "$root/etc/pam.d/kde"

home="$root/home/funkstation"
mkdir -p "$home/.config/autostart" "$home/Desktop"
# No systemd in the container: startplasma starts its services itself.
printf '[General]\nsystemdBoot=false\n' > "$home/.config/startkderc"
# TV-box behaviour: no lock screen, no dimming or suspend.
printf '[Daemon]\nAutolock=false\nLockOnResume=false\n' > "$home/.config/kscreenlockerrc"
printf '[AC][Display]\nDimDisplayWhenIdle=false\nTurnOffDisplayWhenIdle=false\n[AC][SuspendAndShutdown]\nAutoSuspendAction=0\n' > "$home/.config/powerdevilrc"
# Single-click desktop icons like the rest of the living-room UI: keep KDE defaults.
# Autostart nothing: the Plasma panel has the application launcher, Dolphin,
# Konsole, Falkon, System Settings, network, display and audio settings.
rm -f "$home/.config/autostart/fs-konsole.desktop"
# Simple shared-folder shortcut on the desktop.
cat > "$home/Desktop/FunkStation-Mods.desktop" <<'EOF'
[Desktop Entry]
Type=Link
Name=FunkStation Mods
Icon=folder-music
URL[$e]=file:///userdata/funkstation/mods
EOF
chown -R 1000:1000 "$home"

echo "Desktop packages installed:"
inroot pacman -Q plasma-desktop kwin plasma-workspace konsole dolphin falkon plasma-nm kscreen plasma-pa systemsettings mesa ttf-dejavu
du -sh --exclude=proc --exclude=sys --exclude=dev "$root" || true
echo "BUILD_OK"

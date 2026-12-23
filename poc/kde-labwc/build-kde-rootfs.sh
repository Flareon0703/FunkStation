#!/bin/bash
# FunkStation PoC: build a minimal Arch Linux + KDE Plasma rootfs inside
# Batocera's /userdata. Run as root in Batocera. This is a proof of concept,
# not the final installer: it installs one minimal package set.
#
# Layout: /userdata/funkstation/desktop/rootfs (Arch), desktop user uid 1000.
set -euo pipefail

base=/userdata/funkstation/desktop
root="$base/rootfs"
log="$base/logs/build.log"
mkdir -p "$base/logs"
exec > >(tee -a "$log") 2>&1
echo "== $(date) building minimal KDE rootfs"

if [ ! -x "$root/usr/bin/pacman" ]; then
    echo "Downloading Arch Linux bootstrap..."
    mkdir -p "$base"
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
cp -L /etc/resolv.conf "$root/etc/resolv.conf"

# Mirror, parallel downloads, and no download sandbox (Batocera's kernel has
# no Landlock; same settings as the BUA reference).
grep -q '^Server' "$root/etc/pacman.d/mirrorlist" || \
    echo 'Server = https://geo.mirror.pkgbuild.com/$repo/os/$arch' >> "$root/etc/pacman.d/mirrorlist"
sed -i 's/^#ParallelDownloads/ParallelDownloads/; s/^CheckSpace/#CheckSpace/' "$root/etc/pacman.conf"
grep -q '^DisableSandbox' "$root/etc/pacman.conf" || sed -i '/^\[options\]/a DisableSandbox' "$root/etc/pacman.conf"

# Skip docs, man pages and non-English translations (saves several hundred MB).
sed -i '/^# FS desktop poc: start/,/^# FS desktop poc: end/d' "$root/etc/pacman.conf"
sed -i '/^\[options\]/a # FS desktop poc: start\nNoExtract = usr/share/doc/* usr/share/man/* usr/share/info/* usr/share/help/* usr/share/gtk-doc/*\nNoExtract = usr/share/locale/* !usr/share/locale/locale.alias !usr/share/locale/en/* !usr/share/locale/en_*\n# FS desktop poc: end' "$root/etc/pacman.conf"

inroot() { chroot "$root" /usr/bin/env -i HOME=/root TERM=xterm PATH=/usr/bin:/usr/sbin "$@"; }
if [ ! -f "$root/etc/pacman.d/gnupg/pubring.gpg" ] && [ ! -f "$root/etc/pacman.d/gnupg/pubring.kbx" ]; then
    inroot pacman-key --init
    inroot pacman-key --populate archlinux
fi

echo "Installing minimal Plasma packages..."
inroot pacman -Syu --noconfirm --needed \
    plasma-desktop kwin plasma-workspace breeze konsole \
    mesa ttf-dejavu
inroot pacman -Scc --noconfirm >/dev/null 2>&1 || true
rm -rf "$root/var/cache/pacman/pkg/"*

# Locale: C.UTF-8 is built into glibc; no locale-gen needed for the PoC.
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
mkdir -p "$home/.config/autostart"
# No systemd in the container: startplasma starts its services itself.
printf '[General]\nsystemdBoot=false\n' > "$home/.config/startkderc"
# TV-box behaviour: no lock screen, no dimming or suspend.
printf '[Daemon]\nAutolock=false\nLockOnResume=false\n' > "$home/.config/kscreenlockerrc"
printf '[AC][Display]\nDimDisplayWhenIdle=false\nTurnOffDisplayWhenIdle=false\n[AC][SuspendAndShutdown]\nAutoSuspendAction=0\n' > "$home/.config/powerdevilrc"
# Single visible KDE application for the PoC: a Konsole window at login.
cat > "$home/.config/autostart/fs-konsole.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Konsole PoC
Exec=/usr/bin/konsole
X-KDE-autostart-after=panel
EOF
chown -R 1000:1000 "$home"

echo "KDE packages installed:"
inroot pacman -Q plasma-desktop kwin plasma-workspace breeze konsole mesa ttf-dejavu
# The bind-mounted /dev, /sys and /proc can make du fail; the size is informational only.
du -sh --exclude=proc --exclude=sys --exclude=dev "$root" || true
echo "BUILD_OK"

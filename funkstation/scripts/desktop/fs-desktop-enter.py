#!/usr/bin/env python3
"""Run a command inside the FunkStation desktop rootfs.

Creates a private mount namespace, gives the rootfs the devices and sockets a
Wayland desktop needs, maps /userdata so the unprivileged desktop user (uid
1000) can use it, then switches root with pivot_root and executes the command.

The design follows the Batocera Unofficial Add-ons KDE Plasma add-on
(kdeplasma-enter.py, GPL-3); this is a small independent PoC implementation.

Usage: fs-desktop-enter.py <rootfs> <nsfile> <command> [args...]
"""
import ctypes
import os
import platform
import stat
import subprocess
import sys

root, nsfile, command = os.path.abspath(sys.argv[1]), sys.argv[2], sys.argv[3:]
libc = ctypes.CDLL(None, use_errno=True)
libc.mount.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p,
                       ctypes.c_ulong, ctypes.c_void_p]
libc.umount2.argtypes = [ctypes.c_char_p, ctypes.c_int]
MS_REC, MS_PRIVATE, MNT_DETACH = 0x4000, 0x40000, 2
PIVOT_ROOT = {"x86_64": 155, "aarch64": 41}.get(platform.machine())


def check(result, what):
    if result != 0:
        sys.exit(f"fs-desktop-enter: {what} failed: {os.strerror(ctypes.get_errno())}")


def run(*args):
    subprocess.run(args, check=True)


def in_root(path):
    return os.path.join(root, path.lstrip("/"))


def bind(src, dst, recursive=False, readonly=False):
    if not os.path.lexists(src):
        return
    target = in_root(dst)
    if os.path.isdir(src):
        os.makedirs(target, exist_ok=True)
    else:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        if not os.path.exists(target):
            open(target, "a").close()
    run("mount", "--rbind" if recursive else "--bind", src, target)
    if readonly:
        targets = [target]
        with open("/proc/self/mountinfo") as f:
            for line in f:
                mnt = line.split()[4]
                if mnt.startswith(target + "/"):
                    targets.append(mnt)
        for t in targets:
            subprocess.run(["mount", "-o", "remount,bind,ro", t], stderr=subprocess.DEVNULL)


if PIVOT_ROOT is None:
    sys.exit(f"fs-desktop-enter: unsupported architecture {platform.machine()}")

# Private mount tree: nothing we do here is visible to Batocera.
os.unshare(os.CLONE_NEWNS)
check(libc.mount(None, b"/", None, MS_REC | MS_PRIVATE, None), "making mounts private")
run("mount", "--bind", root, root)

# Minimal /dev: no disks, memory or consoles from the host.
dev = in_root("/dev")
os.makedirs(dev, exist_ok=True)
run("mount", "-t", "tmpfs", "-o", "mode=0755,nosuid,noexec", "fs-dev", dev)
# Fresh device nodes with standard modes (Batocera's /dev/null is not 0666),
# so the desktop user can use them without changing the host's nodes.
for name, minor, mode in (("null", 3, 0o666), ("zero", 5, 0o666), ("full", 7, 0o666),
                          ("random", 8, 0o666), ("urandom", 9, 0o666), ("tty", 0, 0o666)):
    node = in_root("/dev/" + name)
    major = 5 if name == "tty" else 1
    os.mknod(node, mode | stat.S_IFCHR, os.makedev(major, minor))
    os.chmod(node, mode)
for node in ("fuse", "uinput"):
    bind("/dev/" + node, "/dev/" + node)
for d in ("dri", "snd", "input"):
    bind("/dev/" + d, "/dev/" + d, recursive=True)
for name in sorted(os.listdir("/dev")):
    if name.startswith(("video", "hidraw")):
        bind("/dev/" + name, "/dev/" + name)
os.makedirs(in_root("/dev/pts"), exist_ok=True)
run("mount", "-t", "devpts", "-o", "newinstance,ptmxmode=0666,mode=0620,gid=5,nosuid,noexec",
    "devpts", in_root("/dev/pts"))
if not os.path.lexists(in_root("/dev/ptmx")):
    os.symlink("pts/ptmx", in_root("/dev/ptmx"))
os.makedirs(in_root("/dev/shm"), exist_ok=True)
run("mount", "-t", "tmpfs", "-o", "mode=1777,nosuid,nodev", "fs-shm", in_root("/dev/shm"))
for link, target in (("fd", "/proc/self/fd"), ("stdin", "/proc/self/fd/0"),
                     ("stdout", "/proc/self/fd/1"), ("stderr", "/proc/self/fd/2")):
    if not os.path.lexists(in_root("/dev/" + link)):
        os.symlink(target, in_root("/dev/" + link))

# Read-only /sys and a fresh /proc.
bind("/sys", "/sys", recursive=True, readonly=True)
os.makedirs(in_root("/proc"), exist_ok=True)
run("mount", "-t", "proc", "proc", in_root("/proc"))

# Only the host sockets Plasma talks to: labwc, PipeWire and PulseAudio.
host_run = in_root("/host-run")
os.makedirs(host_run, exist_ok=True)
run("mount", "-t", "tmpfs", "-o", "mode=0755,nosuid,nodev,noexec", "fs-run", host_run)
for name in ("wayland-0", "pipewire-0", "pulse/native"):
    bind("/run/" + name, "/host-run/" + name)
if os.path.isdir(in_root("/host-run/pulse")):
    os.chmod(in_root("/host-run/pulse"), 0o711)

# /userdata, ID-mapped: root's files look like the desktop user's and what the
# desktop writes is stored as root. Plain bind if ID-mapped mounts fail.
userdata = in_root("/userdata")
os.makedirs(userdata, exist_ok=True)
try:
    run("mount", "--bind", "-o", "X-mount.idmap=b:0:1000:1 b:1000:0:1", "/userdata", userdata)
except subprocess.CalledProcessError:
    run("mount", "--bind", "/userdata", userdata)

# Remember this mount namespace so the launcher can stop leftover processes.
with open(nsfile, "w") as f:
    f.write(os.readlink("/proc/self/ns/mnt"))

# Switch root and drop Batocera's root from view.
os.chdir(root)
os.makedirs(".oldroot", exist_ok=True)
check(libc.syscall(PIVOT_ROOT, b".", b".oldroot"), "pivot_root")
os.chdir("/")
check(libc.umount2(b"/.oldroot", MNT_DETACH), "detaching old root")
os.rmdir("/.oldroot")
os.execv(command[0], command)

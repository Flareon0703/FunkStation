# FunkStation — Stage 2 Revision: Owner Conditions Addressed

**Status:** Stage 1 approved with six conditions. This document addresses all six conditions and presents the revised Stage 2 plan for approval. The KDE proof of concept is in `poc/kde-labwc/` with evidence in `poc/kde-labwc/RESULT.md`. No Stage 2 implementation has started. No public GitHub repository has been created. No paid resource has been used and no money has been spent.

**Date:** 2026-12-23 (PoC results updated; plan text unchanged from 2026-12-22)

**Companion document:** `docs/preflight/TECHNICAL-ARCHITECTURE.md` (Stage 1 preflight; updated where the six conditions change it).

---

## 1. Condition 1 — KDE Plasma + Arch rootfs + labwc proof of concept

**Owner condition:** create a small technical proof of concept for the proposed KDE Plasma + Arch rootfs + labwc architecture. Demonstrate that KDE launches, works correctly and can switch between Gaming Mode and Desktop Mode. Do not build the entire desktop yet.

**Status: done in a local virtual machine (test runs 2026-12-22 and 2026-12-23, same VM).** Reproduce commands are in `poc/kde-labwc/README.md`; results, logs, screenshots and measured limits are in `poc/kde-labwc/RESULT.md`. This was a minimal proof of concept, not the full Desktop Mode product.

### What was tested

- **Host:** the existing Windows laptop, with no administrator rights. Portable QEMU 11.2.0 ran with TCG software CPU emulation (no KVM/WHPX), 2 virtual CPUs, 3 GB RAM, `-cpu max`, and a virtual GPU (`virtio-vga-gl` with `egl-headless` on the host GPU).
- **Base OS:** the official Batocera 44 x86-64-v3 (`zen3`) image, MD5 checked against the published checksum. The test image was resized; Batocera's `autoresize=true` grew `/userdata` to 8.3 GB on first boot. The Batocera SquashFS and userland were not modified.
- **Test harness note:** the initrd extracted from the downloaded image failed its gzip CRC check. To boot the VM, a minimal initramfs was rebuilt from Batocera 44's own pinned init script (`package/batocera/boot/batocera-initramfs/init` at commit `a3638a9...`) and a static BusyBox binary. This is a local VM harness workaround only; it does not change the Batocera root filesystem or the product plan.
- **Gaming Mode baseline:** Batocera booted to labwc and EmulationStation. The Gaming Mode screen was captured from the running compositor (`poc/kde-labwc/evidence/01-gaming-mode.png`).
- **Desktop rootfs:** a minimal Arch Linux rootfs was built inside `/userdata/funkstation/desktop/rootfs` (555 packages, 2.4 GB) with the Arch bootstrap and a small package set: `plasma-desktop` 6.8.4, `kwin` 6.8.4, `plasma-workspace` 6.8.4, `breeze` 6.8.4, `konsole` 26.12.0, `mesa` 26.3.3, `ttf-dejavu`. The build script is `poc/kde-labwc/build-kde-rootfs.sh`. This is deliberately far smaller than the planned Desktop Mode application set.
- **Desktop launch:** `fs-desktop-launch.sh` starts KDE Plasma as UID 1000 inside a private mount namespace with `pivot_root` (not a plain chroot), with KWin nested as a fullscreen Wayland client of Batocera's labwc. The launcher adds the fullscreen window rule to labwc's `rc.xml` at launch time, because Batocera regenerates that file at boot.
- **Switching (4 entries, 4 exits, no reboot):** Desktop Mode was entered twice from a root shell and twice by pressing F1 in EmulationStation (`/usr/bin/filemanagerlauncher` bind-mounted to the launcher at runtime for the test only). Each exit used `fs-desktop-exit.sh`; Plasma exited with status 0, EmulationStation kept running and the screen returned to Gaming Mode. The exact steps and screenshots are in `poc/kde-labwc/RESULT.md`.

### What the proof of concept proves

- Real KDE Plasma 6.8 (KWin in nested Wayland mode, Plasma shell, the Konsole 26.12 application) starts inside Batocera 44's labwc session on x86-64-v3, as an unprivileged UID 1000 user, using an Arch Linux rootfs and the nested-KWin design from Stage 1. KWin composites on OpenGL ES through Mesa/virgl at 1920x1080.
- Keyboard input works end to end (QEMU key events, kernel, labwc, KWin, Konsole). In the real Konsole terminal, `ls`, `id` (`uid=1000(funkstation)`, groups `video`, `input`, `audio`) and a `touch` command were typed; the file appeared in `/userdata` on the Batocera host. KDE's own shortcuts worked too (Show Desktop, Present Windows; Konsole new tab, find bar).
- The screen can switch from Gaming Mode to Desktop Mode and back without a reboot, repeatedly, while EmulationStation keeps running.
- The basic namespace, display-socket and `/userdata` sharing approach works.

### What it does not prove (still Stage 8 work)

- It is **not** the full desktop. It does not include the production rootfs bundle, offline image integration, signed/pinned package snapshot, SBOM, overlay/update model, or the full application set.
- It does not test audio: the VM has no emulated sound card, so no playback was possible. The launcher wires Batocera's PipeWire/Pulse sockets into the container, but this was not exercised. It also does not test pointer/mouse input (keyboard only), network management, Bluetooth, UPower, udisks2, polkit authorization, a private system D-Bus, browser sandboxing, display-mode control, or suspend/shutdown.
- It does not test baseline x86-64, Raspberry Pi 3/4/5, physical GPUs, controllers, or real hardware performance. The VM uses software CPU emulation (TCG) and a virtual GPU: Plasma took about 2.3 to 4.4 minutes to appear after launch and the screen repainted 30-40 seconds after exit. These timings are not representative of real hardware.
- It does not test a real FNF engine or mod, and it contains no FNF assets or music.
- Package downloads were checked by pacman against the Arch Linux keyring (keyring and package integrity checks ran). The exact build notes and any deviations are in `poc/kde-labwc/RESULT.md`.

---

## 2. Condition 2 — Preserve baseline x86-64 support

**Owner condition:** preserve baseline x86-64 support as an important target. x86-64-v3 must not become the only supported PC architecture.

**Policy:** FunkStation keeps **two x86-64 targets** from Stage 2 onward:

1. **x86-64-v3** (`zen3`-derived board): modern PCs with AVX2-class CPUs; Batocera 44 uses labwc/Wayland. This is the first target for Desktop Mode.
2. **Baseline x86-64** (`x86_64`-derived board): older PCs without AVX2; Batocera 44 uses X11/OpenGL. This remains an important Gaming Mode target and is built and tested alongside x86-64-v3. It is not dropped and it is not a second-class afterthought.

**What changes in the plan:**

- **Board configs:** Stage 2 creates both `funkstation-x86_64.board` (baseline) and `funkstation-x86_64-v3.board`. The baseline board does not enable `BR2_x86_x86_64_v3`, AVX2 or the `zen3` target package.
- **No hidden v3 requirement:** FunkStation code, scripts, helper binaries and the default Gaming Mode theme must run on baseline x86-64. No global `-march=x86-64-v3`, no mandatory AVX2 instructions, and no v3-only Python wheels or native libraries in the base image. Any optional component that needs v3 must be clearly separated and must not be required for Gaming Mode.
- **Build and boot tests:** Stage 2/3 build both images. The baseline image is booted in QEMU with a CPU model that lacks AVX2 (for example a pre-Haswell model), in both BIOS and UEFI modes, and must reach Gaming Mode. Logs and screenshots are kept. Physical baseline hardware testing is added when the owner provides a machine.
- **Desktop Mode on baseline x86-64:** not claimed. Batocera 44's baseline board uses X11, not labwc. Stage 8 will evaluate whether enabling labwc on the baseline image is safe across older GPUs, or whether another validated nested-compositor path exists. The result will be measured and reported. Baseline Gaming Mode support does not depend on that outcome.
- **Release criteria:** a release that claims baseline x86-64 support must include a tested baseline image. If a baseline test fails, the failure is documented; the architecture is not silently narrowed to v3 only.

---

## 3. Condition 3 — Free or already-available Linux build environments

**Owner condition:** investigate free or already-available Linux build environments before proposing paid cloud resources. Do not spend money.

**Money spent: none.** All PoC work used free downloads and existing hardware: portable QEMU 11.2.0, the official Batocera 44 image, Arch Linux bootstrap and packages, BusyBox, Python and the existing laptop. No account, subscription, trial credit or payment method was used.

### What was evaluated

| Environment | What is available at no cost | Limits for FunkStation | Verdict |
| --- | --- | --- | --- |
| **Existing Windows laptop** (i5-6300U, 2 cores / 4 threads, 8 GB RAM, about 8.4 GB free disk, no admin shell) | Already present. Portable QEMU with TCG runs the Batocera 44 x86-64-v3 VM and the KDE PoC. | Batocera's build guide asks for 8 GB RAM minimum and roughly 80 GB free for a Pi 3 build and about 165 GB for x86-64. The disk is far too small and the CPU is slow. WSL2 needs administrator rights and a reboot, plus a large external disk; it is not set up. | **Usable for editing, scripts, tests and small VMs only.** Not a full image builder. |
| **GitHub Actions standard hosted runners** (connected account: `Flareon0703`) | Standard Linux runners are free and unlimited for public repositories: 4 vCPU, 16 GB RAM, 14 GB SSD. Private repositories on GitHub Free include 2,000 minutes/month (shared compute allowance). | 14 GB SSD is far below the 80–165 GB needed for a full Batocera image. Larger runners are paid. Public repository creation is blocked by condition 6 until the owner confirms the account and permissions. | **Good for fast checks, frontend builds, scripts and policy tests** once a repository is confirmed. **Not a full image builder.** |
| **GitHub Codespaces Free** (personal account) | 120 core-hours/month and 15 GB-month storage. Default machine: 2 cores, 8 GB RAM, 32 GB storage. | 32 GB disk is still too small for a full Batocera image. Quota is limited (60 hours on a 2-core machine). Needs a GitHub repository and owner confirmation. | **Possible for development and component builds**, not full images. |
| **Oracle Cloud Always Free** | Ampere A1 (ARM64): 2 OCPUs and 12 GB RAM total (1,500 OCPU-hours and 9,000 GB-hours/month), 200 GB block/boot storage total, 5 backups. Two AMD micro VMs (1/8 OCPU, 1 GB RAM each). | Requires a phone number and credit card. A1 capacity is often unavailable and Oracle can reclaim idle instances. The useful free shape is **ARM64**, not x86-64; Batocera's official build container is x86-64 Ubuntu 26.04. 200 GB is enough for one small build, not a comfortable x86-64 + ARM matrix. Needs owner consent and account ownership. | **Not a primary x86-64 builder.** Could be considered later for ARM64 smoke tests only, with owner approval. |
| **Other cloud free tiers** | Short trials or very small instances. | Not enough RAM/disk, time-limited, or require payment details. | Not proposed. |
| **Owner-provided Linux hardware** (if available) | A native x86-64 Linux machine with 16+ GB RAM and 250+ GB free disk would cover x86-64 and Pi 3 builds. | Needs to exist and be made available. | **Best option if available.** |

Sources: [GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners), [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions), [GitHub plans](https://docs.github.com/en/get-started/learning-about-github/githubs-plans), [Codespaces included usage](https://docs.github.com/en/billing/reference/product-usage-included), [Codespaces machine types](https://docs.github.com/en/codespaces/about-codespaces/what-are-codespaces), [Oracle Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm), [Batocera compile guide](https://wiki.batocera.org/compile_batocera.linux).

### Recommendation

- **Do not rent paid cloud resources.** No paid resource is proposed.
- Start Stage 2 with the work that does not need a large builder: repository setup (local until the GitHub gate is confirmed), external tree and board configs, scripts, tests, CI definitions, policy checks and documentation.
- For full image builds, use **existing owner-provided Linux hardware first**. If none exists, the owner can choose to allow free-tier use: GitHub Actions/Codespaces (after the GitHub confirmation) for fast checks and component builds, and optionally an Oracle Always Free account for ARM64 smoke tests. These do not replace a real x86-64 image builder.
- If no builder is available, Stage 2 image-build deliverables wait. The project will not pretend that hosted CI built an image.

---

## 4. Condition 4 — Raspberry Pi 3 Gaming Mode roadmap

**Owner condition:** keep Raspberry Pi 3 Gaming Mode in the roadmap, with honest performance and compatibility testing.

**Roadmap status:** Raspberry Pi 3 (`bcm2837`, AArch64, 1 GB RAM, labwc with GLES2) remains a **first-alpha Gaming Mode target**. It is not removed or replaced by newer Pi models. Desktop Mode is not planned for Pi 3 because 1 GB RAM is not enough for Plasma 6, KWin and a browser.

**Stage 2 and later work:**

- Keep `funkstation-bcm2837.board` derived from Batocera 44's Pi 3 board. Build a Pi 3 dev image when a builder is available.
- QEMU `virt` AArch64 tests are used only for smoke checks: boot, serial log, init services, filesystem layout. They are labelled **simulated** and do not prove Raspberry Pi hardware behaviour.
- Physical Raspberry Pi 3 Model B/B+ tests are required before any performance or compatibility claim. The test plan measures and records:
  - cold boot time to EmulationStation;
  - EmulationStation menu responsiveness and frame rate at 720p;
  - RAM use and free memory at idle and in menus;
  - audio playback, network, USB controller input, SD/USB storage speed and thermals;
  - the 720p H.264 splash path with hardware decode (`drm-copy`).
- **FNF engines on Pi 3:** no released Linux ARM64 engine build has been verified on hardware. Stage 5/11 will build and test an ARM64 engine candidate (for example the Codename ARM64 work, which is CI-only upstream) and record the result. Until then, engine support on Pi 3 is **unverified**. If an engine is not playable, the compatibility matrix says so; Pi 3 Gaming Mode still covers EmulationStation and supported Batocera systems.
- **Hardware needed from the owner for physical tests:** Raspberry Pi 3 Model B/B+, power supply, adequate SD card or USB storage, and a controller. A Pi 4 or Pi 5 test does not count as a Pi 3 test.

---

## 5. Condition 5 — Copyrighted FNF assets and music

**Owner condition:** keep all copyrighted FNF assets and music out of redistributable images unless the required permissions exist. Prioritise original FunkStation artwork and user-imported content.

**Policy (binding for every stage and release):**

1. **No copyrighted FNF assets or music in redistributable images, repositories, release assets or documentation bundles** unless FunkStation has documented, written permission from the rights holder for that specific use. This includes FNF character art, sprites, backgrounds, icons, fonts, voices, sound effects, music, and fan-made remixes or covers whose rights are not cleared.
2. **No engine build that contains those assets.** Only asset-free engine builds or user-imported content may be distributed. If an upstream engine release archive includes FNF assets, FunkStation does not redistribute that archive as-is.
3. **Original FunkStation artwork first.** The default theme, logo, mascot, icons, backgrounds, boot animation, UI sounds and music must be original work or properly licensed work. Each asset records its author, source, licence and permission in the asset manifest. The owner-supplied reference GIF is a reference only; it is not shipped.
4. **User-imported content is the path for FNF assets.** Users import their own legally obtained assets, mods and music into `/userdata/funkstation/`. FunkStation does not download or bundle copyrighted FNF assets or music. The UI shows clearly when a mod needs user-supplied assets.
5. **Mods and GameBanana:** mods are downloaded from the original source only when the user asks, with the author's licence and credit shown. FunkStation does not mirror or bundle mods, and does not include fan music.
6. **Acceptance testing:** real FNF assets needed for engine acceptance tests are supplied by the owner with documented provenance or permission, kept outside the repository and images, and never committed. Test evidence must not leak restricted assets into the repository.
7. **Enforcement:** CI policy checks reject banned filenames, hashes, asset signatures and known FNF music/art in images and release artifacts. Release review checks the asset manifest and licence bundle. A legal review is required before the first public release.

The PoC in this change uses no FNF assets or music. Its screenshots show Batocera's default EmulationStation screen and KDE Plasma/Konsole only.

---

## 6. Condition 6 — No public GitHub repository before explicit confirmation

**Owner condition:** do not create a public GitHub repository until I explicitly confirm the account and permissions.

**Current state:** no GitHub repository has been created, no remote has been added and nothing has been pushed. The connected account visible in the workspace is `Flareon0703` (`github_hyades-prine`).

**Rule for Stage 2:**

- No public repository, no push and no release until the owner explicitly confirms:
  1. the GitHub account or organisation that will own the repository (`Flareon0703` or another);
  2. the repository name and visibility (public or private first);
  3. who has permission to create, push and administer it;
  4. the project licence and contribution terms.
- Stage 2 can start with a **local** Git repository after plan approval. Remote creation waits for the owner's explicit confirmation. If the owner wants a private repository first, that also needs explicit confirmation.
- No secrets, tokens, private keys, build outputs, large binaries or restricted assets go into Git.

---

## 7. Revised Stage 2 plan (approval requested)

**Objective:** establish the FunkStation repository and OS foundation on the pinned Batocera 44 base, with the six conditions built into the work from the start.

**Effort:** M, about 2–3 person-weeks. Image-dependent work can extend the calendar if a builder is not available.

### Preconditions and gates

1. Owner approves this revised Stage 2 plan.
2. Owner confirms the GitHub account, visibility and permissions before any remote repository is created.
3. Builder decision: owner-provided Linux x86-64 hardware is preferred. If none is available, the owner may approve free-tier use for fast checks and component builds. No paid cloud is used.
4. No FNF assets or music are used in any Stage 2 artifact.

### Workstreams and deliverables

| # | Workstream | Deliverables | Exit check |
| --- | --- | --- | --- |
| 2.1 | **Repository and governance** | Local Git repository with pinned Batocera 44 history/import plan, FunkStation commits, README, BUILDING, CONTRIBUTING, licence and notice files, issue templates, `.gitignore` for images/build outputs/secrets/test assets. Remote creation only after the owner's GitHub confirmation. | Repository exists locally; no restricted assets or secrets; remote gate respected. |
| 2.2 | **Build tree and board configs** | External tree with `funkstation-x86_64.board` (baseline), `funkstation-x86_64-v3.board` and `funkstation-bcm2837.board`; pinned Batocera/Buildroot/ES revisions; package skeletons (`funkstation-core`, `funkstation-helper`, `funkstation-desktop` placeholder, theme/splash placeholders with original or placeholder art); minimal identity/branding overlay. | Defconfigs generate for all three boards; baseline board has no v3 flags; package recipes parse. |
| 2.3 | **First dev images** (needs builder) | Unmodified-derived FunkStation dev images for x86-64-v3 and baseline x86-64; Pi 3 image when the builder is available. No KDE rootfs inside the image yet; Desktop Mode stays a separate PoC in Stage 2. | x86-64-v3 and baseline images boot to Gaming Mode in QEMU (BIOS and UEFI for x86; baseline CPU model without AVX2); logs and screenshots saved. Pi 3 image boots in QEMU `virt` (simulated) or physical hardware if available. |
| 2.4 | **CI and fast checks** | GitHub Actions workflow definitions for lint, Python/shell tests, JSON/XML validation, asset-policy scan, docs link check, frontend build check; local scripts that run the same checks without GitHub. | Checks pass locally; workflows are ready to run once a remote repository is confirmed. No claim that hosted CI built an image. |
| 2.5 | **Desktop PoC handover** | Keep `poc/kde-labwc/` scripts, build recipe and evidence in the repository; record the measured limits and Stage 8 follow-up items. No full desktop implementation in Stage 2. | PoC evidence is reproducible from the documented steps; Stage 8 backlog lists the missing services and tests. |
| 2.6 | **Policy and risk records** | Asset policy check, licence/provenance manifest template, updated risk register, Stage 2 report with what was built, what was not, and what is blocked. | Report lists every test result honestly; blocked items are not hidden. |

### What Stage 2 does not include

- Full KDE Desktop Mode integration (Stage 8): bundled offline rootfs, overlay/update model, polkit/private D-Bus, NetworkManager/BlueZ/UPower/udisks2, audio/display bridges, browser sandbox, full app set.
- Engine manager (Stage 5), mod manager (Stage 6), GameBanana (Stage 7), custom EmulationStation carousel (Stage 4), signed update/recovery implementation (Stage 3/12).
- Desktop Mode on baseline x86-64, Pi 3, Pi 4 or Pi 5.
- Any copyrighted FNF assets or music.
- Any paid cloud resource or public GitHub repository before explicit confirmation.

### Sequence

1. **After approval:** create the local repository and pinned source import; add external tree, three board configs, package skeletons, policy checks and CI definitions. This work needs no large builder.
2. **When a builder is available:** build the x86-64-v3 and baseline images, boot both in QEMU, build the Pi 3 image and run QEMU smoke checks. If the owner provides a Pi 3, run physical smoke checks.
3. **Close Stage 2:** publish the Stage 2 report with logs, screenshots, known gaps and the Stage 3 plan. Stage 3 does not start until the Stage 2 gate is accepted.

### Approval requested

1. Approve this revised Stage 2 plan.
2. Confirm the builder path: existing Linux hardware, or approved free-tier accounts (no paid cloud).
3. Confirm the GitHub account (`Flareon0703` or another), repository visibility, permissions and licence before any remote repository is created.
4. Confirm the asset policy and how legally owned FNF test assets will be supplied outside the repository.
5. State which physical hardware is available for Pi 3, controller and baseline x86-64 tests.

---

## 8. Sources added for this revision

- KDE PoC evidence: `poc/kde-labwc/RESULT.md`, `poc/kde-labwc/evidence/`.
- Batocera 44 x86-64-v3 image: `https://mirrors.o2switch.fr/batocera/x86-64-v3/stable/last/batocera-zen3-x86-64-v3-44-20261116.img.gz` (MD5 checked).
- Batocera 44 initramfs script: `package/batocera/boot/batocera-initramfs/init` at commit `a3638a92778e8c4a7d2e69fc329ca77e6c901e90`.
- Arch Linux bootstrap: `https://geo.mirror.pkgbuild.com/iso/latest/archlinux-bootstrap-x86_64.tar.zst`.
- Batocera Unofficial Add-Ons KDE Plasma Desktop reference: `https://batoaddons.app/docs/system-utilities/kde-plasma-desktop`.
- GitHub-hosted runners: `https://docs.github.com/en/actions/reference/runners/github-hosted-runners`.
- GitHub Actions billing: `https://docs.github.com/en/billing/concepts/product-billing/github-actions`.
- GitHub plans and included usage: `https://docs.github.com/en/get-started/learning-about-github/githubs-plans`, `https://docs.github.com/en/billing/reference/product-usage-included`.
- GitHub Codespaces: `https://docs.github.com/en/codespaces/about-codespaces/what-are-codespaces`.
- Oracle Cloud Always Free resources: `https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm`.
- Batocera compile requirements: `https://wiki.batocera.org/compile_batocera.linux`.

#!/usr/bin/env python3
"""Write the engine adapter manifests to funkstation/adapters/*.json.

FunkEngine is bundled and tested. The external engines are data-only adapters:
FunkStation does not redistribute third-party engine archives (they contain
copyrighted FNF assets), and none of the external launch commands have been
verified in the FunkStation VM yet. Each manifest says so explicitly.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "funkstation" / "adapters"

COMMON_OS = ["linux"]
COMMON_ARCH = ["x86_64"]
WEB_NOTE = (
    "Official engine archives contain Friday Night Funkin' assets and are not redistributed "
    "by FunkStation. Download the Linux build from the engine's own project page and pass the "
    "archive to: funkstation engines install <engine_id> <archive>"
)


def adapter(
    engine_id: str,
    display_name: str,
    engine_version: str,
    *,
    description: str,
    support_status: str,
    dependencies: list[str],
    executable: str,
    args: list[str],
    mod_formats: list[str],
    detection_signatures: list[str],
    save_locations: list[str],
    config_locations: list[str],
    known_limitations: list[str],
    provenance: dict,
    mod_link: str | None = None,
    demo: dict | None = None,
    env: dict | None = None,
    extra: dict | None = None,
) -> dict:
    launch: dict = {"executable": executable, "args": args}
    if env:
        launch["env"] = env
    if mod_link:
        launch["mod_link"] = mod_link
    data = {
        "engine_id": engine_id,
        "display_name": display_name,
        "engine_version": engine_version,
        "description": description,
        "supported_os": COMMON_OS,
        "supported_arch": COMMON_ARCH,
        "support_status": support_status,
        "dependencies": dependencies,
        "launch": launch,
        "optional_song_args": ["--song", "{song}"] if engine_id == "funkengine" else [],
        "mod_formats": mod_formats,
        "detection_signatures": detection_signatures,
        "save_locations": save_locations,
        "config_locations": config_locations,
        "known_limitations": known_limitations,
        "provenance": provenance,
    }
    if demo:
        data["demo"] = demo
    if extra:
        data.update(extra)
    return data


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    adapters = []

    adapters.append(
        adapter(
            "funkengine",
            "FunkEngine",
            "0.1.0",
            description=(
                "FunkEngine is FunkStation's own original rhythm engine for the FunkPack format. "
                "It is bundled with FunkStation, needs no third-party assets and stores one best "
                "score per song in the mod's isolated save folder."
            ),
            support_status="bundled and verified (x86-64 VM, 2026-12-23)",
            dependencies=["python3", "pygame-ce 2.5.8 (bundled manylinux wheel)", "SDL2 / SDL2_mixer (bundled in the wheel)", "OpenGL/GLES via SDL2"],
            executable="bin/fs-engine",
            args=["--mod", "{mod_dir}", "--home", "{home}", "--save-dir", "{save_dir}"],
            mod_formats=["funkpack"],
            detection_signatures=["pack.json with format=funkpack", "charts/*.json", "audio/*.wav|ogg"],
            save_locations=["{save_dir} (per-mod: saves/<mod_id>/scores.json)", "{home}/.local/share/funkengine"],
            config_locations=["{mod_dir}/pack.json", "{data_root}/settings/engines.json"],
            known_limitations=[
                "Plays FunkPack mods only (original format, not Psych Engine or Codename Engine mods).",
                "One-player, four-key keyboard/controller play; no opponent charts, vocals or story mode.",
                "Fullscreen is verified under Batocera's labwc/Wayland session in QEMU; physical GPUs are untested.",
            ],
            provenance={
                "author": "FunkStation project",
                "url": "https://github.com/Flareon0703/FunkStation",
                "licence": "GPL-3.0-or-later (FunkStation code); pygame-ce is LGPL-2.1",
                "redistribution": "bundled with FunkStation (original code and original demo assets only)",
                "verified": True,
            },
            demo={"mod_id": "neon-pulse"},
        )
    )

    psych_common_limits = [
        "Engine archive is NOT bundled (it contains copyrighted FNF assets). Install it from your own official download.",
        "Launch command and executable name are not verified in the FunkStation VM (adapter-only status).",
        "The launcher links the active mod into the engine's mods/<mod_id> folder; mods that hard-code folder names may need manual edits.",
        "Linux builds of Psych Engine are community ports; check your archive layout matches this adapter (executable at the engine root).",
    ]
    adapters.append(
        adapter(
            "psych-engine",
            "Psych Engine",
            "1.0.4",
            description=(
                "Popular community FNF engine by Shadow Mario. FunkStation has an adapter prepared for "
                "Psych Engine 1.0.4 data/ mods (data/ folders with charts, songs, stages). Adapter only: "
                "no Psych archive is bundled and the launch command has not been verified here."
            ),
            support_status="adapter only - not verified",
            dependencies=["glibc", "SDL2 / OpenGL", "OpenAL or ALSA/PipeWire (bundled with the engine build)"],
            executable="PsychEngine",
            args=[],
            mod_link="mods/{mod_id}",
            mod_formats=["psych-engine"],
            detection_signatures=["data/ folder", "data/charts/*.json", "data/songs/*/Inst.ogg", "mods/modTemplate.zip"],
            save_locations=["{save_dir}/home/.config/PsychEngine", "{engine_dir}/mods/{mod_id}/saves"],
            config_locations=["{save_dir}/home/.config/PsychEngine", "{engine_dir}/manifest/default.json"],
            known_limitations=psych_common_limits,
            provenance={
                "author": "Shadow Mario and contributors",
                "url": "https://github.com/ShadowMario/FNF-PsychEngine",
                "licence": "Apache-2.0 (code); FNF assets are not covered and not redistributed",
                "redistribution": "not redistributed - " + WEB_NOTE,
                "inspected": "Archive layout inspected (860 files); no launch test in FunkStation VM",
                "verified": False,
            },
        )
    )
    adapters.append(
        adapter(
            "psych-engine-ek",
            "Psych Engine EK",
            "0.4.6",
            description=(
                "Extension fork of Psych Engine (EK) with extra features. Adapter prepared for Psych-style "
                "data/ mods; adapter only, launch command not verified."
            ),
            support_status="adapter only - not verified",
            dependencies=["glibc", "SDL2 / OpenGL", "OpenAL or ALSA/PipeWire (bundled with the engine build)"],
            executable="PsychEngine",
            args=[],
            mod_link="mods/{mod_id}",
            mod_formats=["psych-engine"],
            detection_signatures=["data/ folder", "data/charts/*.json", "data/songs/*/Inst.ogg"],
            save_locations=["{save_dir}/home/.config/PsychEngine-EK", "{engine_dir}/mods/{mod_id}/saves"],
            config_locations=["{save_dir}/home/.config/PsychEngine-EK"],
            known_limitations=psych_common_limits + ["EK versions differ in mod compatibility; use the version the mod author names."],
            provenance={
                "author": "Psych Engine EK contributors (fork of Shadow Mario's Psych Engine)",
                "url": "https://github.com/ShadowMario/FNF-PsychEngine",
                "licence": "Apache-2.0 for inherited code; fork licence not reviewed",
                "redistribution": "not redistributed - " + WEB_NOTE,
                "verified": False,
            },
        )
    )
    adapters.append(
        adapter(
            "kade-engine",
            "Kade Engine",
            "1.8",
            description=(
                "Classic early FNF engine by KadeDev, widely used for older mods. Adapter prepared for "
                "data/ layouts; adapter only, launch command not verified."
            ),
            support_status="adapter only - not verified",
            dependencies=["glibc", "SDL2 / OpenGL", "OpenAL or ALSA/PipeWire (bundled with the engine build)"],
            executable="KadeEngine",
            args=[],
            mod_link="mods/{mod_id}",
            mod_formats=["psych-engine"],
            detection_signatures=["data/ folder", "assets/data/*.json", "assets/music/*/Inst.ogg"],
            save_locations=["{save_dir}/home/.config/KadeEngine"],
            config_locations=["{save_dir}/home/.config/KadeEngine"],
            known_limitations=psych_common_limits + [
                "Kade Engine mods usually ship as full builds, not modular data/ folders; many will be detected as unknown format.",
            ],
            provenance={
                "author": "KadeDev and contributors",
                "url": "https://github.com/KadeDev/Kade-Engine",
                "licence": "Apache-2.0 for code; assets not covered",
                "redistribution": "not redistributed - " + WEB_NOTE,
                "verified": False,
            },
        )
    )
    adapters.append(
        adapter(
            "leather-engine",
            "Leather Engine",
            "0.4.2",
            description=(
                "Lightweight FNF engine derived from Psych Engine, focused on softcoded mods. Adapter "
                "prepared for Psych-style data/ mods; adapter only, launch command not verified."
            ),
            support_status="adapter only - not verified",
            dependencies=["glibc", "SDL2 / OpenGL", "OpenAL or ALSA/PipeWire (bundled with the engine build)"],
            executable="LeatherEngine",
            args=[],
            mod_link="mods/{mod_id}",
            mod_formats=["psych-engine"],
            detection_signatures=["data/ folder", "data/charts/*.json", "data/songs/*/Inst.ogg"],
            save_locations=["{save_dir}/home/.config/LeatherEngine", "{engine_dir}/mods/{mod_id}/saves"],
            config_locations=["{save_dir}/home/.config/LeatherEngine"],
            known_limitations=psych_common_limits + ["Leather Engine has its own softcode extensions that Psych Engine cannot run."],
            provenance={
                "author": "Leather Engine contributors",
                "url": "https://github.com/Leather128/LeatherEngine",
                "licence": "Apache-2.0 for inherited code; assets not covered",
                "redistribution": "not redistributed - " + WEB_NOTE,
                "verified": False,
            },
        )
    )
    adapters.append(
        adapter(
            "codename-engine",
            "Codename Engine",
            "rc4",
            description=(
                "Modern FNF engine with its own mod format (data/config/modpack.ini). Adapter prepared "
                "for Codename Engine mods; adapter only, launch command not verified."
            ),
            support_status="adapter only - not verified",
            dependencies=["glibc", "SDL2 / OpenGL", "ALSA/PipeWire"],
            executable="CodenameEngine",
            args=[],
            mod_link="mods/{mod_id}",
            mod_formats=["codename-engine"],
            detection_signatures=["data/config/modpack.ini", "data/ folder"],
            save_locations=["{save_dir}/home/.config/CodenameEngine", "{engine_dir}/mods/{mod_id}/saves"],
            config_locations=["{save_dir}/home/.config/CodenameEngine"],
            known_limitations=[
                "Engine archive is NOT bundled (it contains copyrighted FNF assets). Install it from your own official download.",
                "Launch command and executable name are not verified in the FunkStation VM (adapter-only status).",
                "Codename Engine rc4 mods use data/config/modpack.ini; older Codename mods may need a different release.",
            ],
            provenance={
                "author": "Codename Engine contributors",
                "url": "https://github.com/CodenameCrew/CodenameEngine",
                "licence": "See upstream repository; FNF assets not covered",
                "redistribution": "not redistributed - " + WEB_NOTE,
                "verified": False,
            },
        )
    )
    adapters.append(
        adapter(
            "v-slice",
            "V-Slice (FNF 0.3+)",
            "0.3.x",
            description=(
                "The Funkin' Crew's V-Slice rewrite. There is no stable Linux standalone mod loader "
                "that FunkStation can launch today; this adapter is a research placeholder only."
            ),
            support_status="research only - no verified Linux mod loader",
            dependencies=["glibc", "SDL2 / OpenGL", "hashlink/hxcpp runtime (upstream build dependent)"],
            executable="Funkin",
            args=[],
            mod_formats=[],
            detection_signatures=["mods/ folder with V-Slice mod folders", "assets/shared/"],
            save_locations=["{save_dir}/home/.config/Funkin"],
            config_locations=["{save_dir}/home/.config/Funkin"],
            known_limitations=[
                "V-Slice mod folders are not auto-detected or launchable in this alpha (no mod_formats are enabled).",
                "No verified Linux build or launch command; kept in the catalog so the adapter data is ready for future work.",
            ],
            provenance={
                "author": "Funkin' Crew",
                "url": "https://github.com/FunkinCrew/Funkin",
                "licence": "See upstream repository; assets not covered",
                "redistribution": "not redistributed",
                "verified": False,
            },
        )
    )

    for data in adapters:
        path = OUT / f"{data['engine_id']}.json"
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print("adapter", path.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

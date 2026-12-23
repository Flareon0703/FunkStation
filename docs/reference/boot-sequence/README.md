# FunkStation boot sequence reference

This folder holds the owner-supplied visual reference for the startup sequence.

- File: `neon-funkstation-boot-sequence.gif`
- Supplied by: project owner, from the owner's Downloads folder
- Copied: 2026-12-22
- Status: visual direction only. This is not a final release asset.

## What the file contains

Measured on 2026-12-22 with Pillow 13.0.0 (Python 3.12.10):

| Property | Value |
| --- | --- |
| Format | GIF89a, animated, loops forever |
| Size | 553 x 309 pixels (16:9) |
| Frames | 9 |
| Frame delay | 180 ms each |
| Total duration | 1.62 s |
| Frame rate | 5.56 fps average |
| Colours | 8-bit indexed palette, 256 colours |
| Frame disposal | Restore to background |

The frames show one composed illustration with a short fade-and-reveal:

1. Near-black screen with faint line art.
2. Neon background and outlines brighten; crown becomes visible.
3. Logo begins to appear; character silhouettes become brighter.
4. Full logo; "POWERED BY FUNKSTATION"; equaliser bars.
5. "Starting FunkStation..." and spinner appear.
6-9. Small changes to the equaliser bars, glow and spinner.

Visible elements in the final composition:

- "FUNKSTATION" wordmark in white, with a crown above it.
- Neon blue, purple, pink and cyan background with stars, lightning and a checkerboard corner.
- Character with cap and microphone on the left; character with long hair on the right.
- Ducky mascot at the lower right.
- "POWERED BY FUNKSTATION" tagline.
- Equaliser bars and "Starting FunkStation..." with a circular loading indicator.

## Why it cannot be the final boot animation

- 553 x 309 is far below 1920 x 1080. Enlarging it would look soft and would break the high-quality asset rule.
- 1.62 s at 5.56 fps does not meet the 6-8 s target and would look like a slideshow on a large screen.
- A 256-colour GIF has banding in neon gradients and glow. Video must use full colour (H.264, yuv420p).
- The characters look close to Friday Night Funkin' characters. They must not ship unless the project owns them or has written permission. The final art must use original, licensed characters that keep only the style and energy of the reference.

## Planned use

The reference is the master art direction for Stage 9. Stage 9 will recreate the composition as clean, layered high-resolution artwork and animate it. It will not upscale this GIF.

Planned deliverables:

- 1920 x 1080, 30 fps master video for x86-64.
- 1280 x 720, 30 fps video for Raspberry Pi 3, using the same art and timing.
- Static poster frame for the bootloader and early framebuffer logo.
- Optional startup sound (original or licensed), controlled by the user's volume and mute settings.
- Shutdown and restart transitions in the same visual language.
- Source artwork and project files kept in the repository so the sequence can be edited later.

Target timeline (to be checked against boot logs):

| Time | Beat |
| --- | --- |
| 0.0-0.5 s | Fade in from black, faint outline. |
| 0.5-1.8 s | Background, crown, checkerboard and neon lighting build. |
| 1.8-3.0 s | Logo reveal with light sweep; characters and Ducky enter. |
| 3.0-5.8 s | Tagline, animated equaliser, loading spinner and "Starting FunkStation...". |
| 5.8-6.5 s | Fade out / hand off to Gaming Mode. |

The skip action and the boot-time budget are defined in `docs/preflight/TECHNICAL-ARCHITECTURE.md` (section 7.2).

## Rights note

The owner supplied this reference. That does not prove the project has rights to every character or element in it. Before release, record the provenance and licence of every final art asset, font and sound. Do not ship the reference GIF in the OS image or in a release.

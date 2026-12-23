# Themes

FunkStation themes are **data only**. A theme is a folder with `theme.json`
and optional images, a font and a sound list. Themes never contain scripts or
executables and never supply launch commands. `funkstation themes apply <id>`
renders the EmulationStation theme from FunkStation's own XML template.

## Built-in themes

| ID | Name | Palette idea |
| --- | --- | --- |
| `funkstation-neon` | FunkStation Neon | deep indigo, neon pink and cyan (default) |
| `sunset-pink` | Sunset Pink | warm pink and orange sunset |
| `electric-cyan` | Electric Cyan | teal and electric blue |

Each built-in theme folder (`funkstation/themes/<id>/`) contains `theme.json`
and `art/`:

- `bg.png` — background for system view and game view
- `logo.png` — brand logo (fallback system logo)
- `startup.png` — startup artwork (copied to `/userdata/splash/boot-logo.png`)
- `logo-fnfmods.png`, `logo-fnfengines.png`, `logo-funkrecent.png`,
  `logo-funkfavourites.png`, `logo-funkcollections.png`, `logo-ports.png` —
  one logo per carousel system

## theme.json

```json
{
  "name": "My Theme",
  "version": "1.0",
  "description": "Short description",
  "palette": {
    "background": "#141034",
    "background2": "#243b6b",
    "primary": "#ff4fc8",
    "secondary": "#39e6ff",
    "pink": "#ff44aa",
    "blue": "#4488ff",
    "text": "#ffffff",
    "muted": "#b9b6d6",
    "accent": "#ffe66d"
  },
  "layout": "classic",
  "transition": "fade",
  "background": "art/bg.png",
  "logo": "art/logo.png",
  "startup_art": "art/startup.png",
  "font": "fonts/MyFont.ttf",
  "sounds": ["sounds/select.wav"],
  "playlist": "default"
}
```

Rules (`themes.validate_theme`):

- Folder name / id: `^[a-z0-9][a-z0-9-]{1,47}$`.
- `name` required; `palette` must contain all nine keys, each `#rrggbb`.
- `layout`: `classic` or `centered`; `transition`: `fade`, `instant` or
  `slide`.
- Asset paths must stay inside the theme folder, must be regular files of the
  right type (images: png/jpg/jpeg/webp, startup art: png/jpg/jpeg, font:
  ttf/otf) and at most 20 MB each.
- `sounds`: list of existing `.wav` or `.ogg` files inside the folder.
- Scripts and executables (`.sh .py .exe .so .dll .bin ...`) and symbolic
  links are rejected.

## Import and apply

```
funkstation themes validate /path/to/my-theme
funkstation themes import /path/to/my-theme --id my-theme
funkstation themes apply my-theme
funkstation frontend restart        # or reboot; EmulationStation reloads the theme
```

`apply` does three things:

1. Renders `/userdata/themes/funkstation/` (EmulationStation theme set
   `funkstation`):
   - `theme.xml` — generated from the FunkStation template with the palette,
   - `art/system-bg.png`, `art/game-bg.png`, `art/system-logo.png`,
     `art/logo-<system>.png`,
   - `fonts/DejaVuSans-Bold.ttf`,
   - `<system>/theme.xml` for each of the six systems (includes the root
     `theme.xml` and overrides the logo path).
2. Merges `es_settings.cfg`: `ThemeSet=funkstation`, `LoadEmptySystems=true`,
   `CollectionSystemsAuto=""`, `CollectionSystemsCustom=""` (other keys are
   preserved).
3. Copies `startup_art` (or the theme's `startup.png`) to
   `/userdata/splash/boot-logo.png` so Batocera uses it as the boot logo.

## EmulationStation layout produced by the template

System view (carousel):

- background image filling the screen,
- per-system logo at centre top (`0.5 0.255`, max 0.66 × 0.22),
- tagline "FUNKSTATION ALPHA - PRESS START TO FUNK" at the lower centre,
- help bar colours from the palette.

Game view (basic, detailed):

- top bar with system logo at top-left,
- game list on the left with a matte and accent bar,
- cover frame and `md_image` on the right,
- metadata rows (Players, Genre, Developer, Publisher, Released) at the bottom
  of the right panel,
- description text (`md_description`) below the metadata.

Known cosmetic limits: long descriptions clip at the panel edge
(`KNOWN-ISSUES.md` item 14). EmulationStation shows the system carousel in its
own built-in layout; the theme controls colours, backgrounds and logos, while
the carousel strip itself comes from Batocera.

<div align="center">

<img src="docs/hero.jpg" alt="Dot Orbit wallpaper on an ultrawide" width="100%">

# Rice Studio

**A complete KDE Plasma rice plus a desktop app to switch, tweak, preview and save whole-desktop looks.**

Wallpapers · lock screens · colours · icons · panels & widgets · kitty · zsh · starship, all in one preset.

![KDE Plasma 6](https://img.shields.io/badge/KDE_Plasma-6-1d99f3?logo=kde&logoColor=white)
![Wayland](https://img.shields.io/badge/Wayland-ready-ffbc00?logo=wayland&logoColor=black)
![GTK4 + libadwaita](https://img.shields.io/badge/GTK4-libadwaita-4a86cf?logo=gtk&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11+-3776ab?logo=python&logoColor=white)
![kitty](https://img.shields.io/badge/terminal-kitty-6f42c1)
![CachyOS](https://img.shields.io/badge/CachyOS-supported-00aa88?logo=archlinux&logoColor=white)
![Bazzite](https://img.shields.io/badge/Bazzite-supported-8c5cff?logo=fedora&logoColor=white)

[Rice Studio](#rice-studio) · [Looks](#the-four-looks) · [Wallpapers](#wallpapers) · [Terminal & prompt](#terminal--prompt) · [Install](#install) · [Layout](#repository-layout)

</div>

---

## Rice Studio

A native GTK4 / libadwaita app for KDE Plasma. Every **preset is a whole desktop**, and applying one always saves a **restore point** first, so nothing is ever lost.

<img src="docs/screenshots/home.png" alt="Rice Studio – presets" width="100%">

### Features

| | |
|---|---|
| **Live previews** | Your real monitor arrangement is drawn with the chosen wallpapers, panels, desktop widgets, a file manager and a terminal, updating as you edit. |
| **Whole-desktop presets** | Wallpaper per screen, lock screen, colour scheme, accent, Plasma style, icons, cursor, window borders, kitty, zsh and the starship prompt. |
| **Panels, widgets & icons** | Saves and restores taskbars, panel widgets and their order, desktop widgets with their positions, desktop icons and (optionally) KWin settings. |
| **Snapshot your desktop** | *Save current desktop* captures exactly what you have now, including your own kitty/zsh files byte-for-byte. |
| **Restore points & Undo** | Created automatically before every apply. One-click *Undo* toast, star restore points to keep them forever. |
| **Schedule** | Switch looks at set times (e.g. Day 07:00 → Slate 17:00 → Night 21:00) via a systemd user timer. Never touches panels. |
| **Title bar, corners and border** | Turn kitty's title bar (close / minimize / maximize) on or off, round window corners with any radius, and add a coloured border. |
| **Global themes** | Use any installed global theme (WhiteSur, Breeze, Fedora…) including its panel layout, e.g. WhiteSur's top bar with a global menu and a centred dock, shown in the preview before you apply. |
| **Multi-monitor aware** | Ultrawide screens automatically get the 21:9 version of a wallpaper; per-screen overrides are one click. |
| **CLI too** | `rice-studio apply Night`, `rice-studio snapshot "Gaming"`, `rice-studio restore`. |
| **Icons, not emoji** | Prompts use Nerd Font icons (your distro logo: CachyOS/Arch, Fedora/Bazzite…, folder, git branch) with no emoji anywhere. |

### Editor

<table>
<tr>
<td width="50%"><img src="docs/screenshots/editor-wallpaper.png" alt="Wallpaper tab"><br><sub><b>Wallpaper</b>: all screens, one screen, or the lock screen</sub></td>
<td width="50%"><img src="docs/screenshots/editor-look.png" alt="Look tab"><br><sub><b>Look</b>: colour scheme, accent, Plasma style, icons, cursor, borders</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/editor-terminal.png" alt="Terminal tab"><br><sub><b>Terminal</b>: 11 palettes, fine-tuning, font, opacity, blur, padding, tabs</sub></td>
<td><img src="docs/screenshots/editor-prompt.png" alt="Prompt tab"><br><sub><b>Prompt</b>: four starship styles, zsh with suggestions & highlighting</sub></td>
</tr>
<tr>
<td><img src="docs/screenshots/editor-panels.png" alt="Panels tab"><br><sub><b>Panels</b>: what is saved, per screen, and options to replace it</sub></td>
<td><img src="docs/screenshots/restore-points.png" alt="Restore points"><br><sub><b>Restore points</b>: go back to any earlier state</sub></td>
</tr>
</table>

<details>
<summary><b>Schedule</b></summary>
<br>
<img src="docs/screenshots/schedule.png" alt="Schedule" width="100%">
</details>

---

## The four looks

Two for the time of day and two neutral ones that work any time. Each pairs a wallpaper set (16:9, 21:9 and lock screen) with a Plasma colour scheme, a kitty palette and a matching prompt.

| | |
|---|---|
| <img src="docs/looks/night.png" alt="Night"> | **Night · Lantern Tide**<br>True black for OLED panels with a cool blue accent. Moonlit ridges. |
| <img src="docs/looks/day.png" alt="Day"> | **Day · Fjord Morning**<br>Light, airy fjord blues with Breeze Light. |
| <img src="docs/looks/moss.png" alt="Moss"> | **Moss · Moss & Stone**<br>Muted greens and stone, calm at any hour. |
| <img src="docs/looks/slate.png" alt="Slate"> | **Slate · Slate Bauhaus**<br>Warm sand on slate, Bauhaus shapes. Great for evenings. |

---

## Wallpapers

Every wallpaper ships in **3840×2160** and **3440×1440** (ultrawide), all generated by the scripts in [`generators/`](generators).

**Theme sets**, with matching lock screens
<img src="docs/wallpapers/themes.jpg" alt="Theme wallpapers" width="100%">

**Generative**: aurora, dunes, flow field, planet, liquid and topographic
<img src="docs/wallpapers/extra.jpg" alt="Generative wallpapers" width="100%">

**Minimal**, two colours or more, crisp edges
<img src="docs/wallpapers/minimal.jpg" alt="Minimal wallpapers" width="100%">

**Detailed · Dot Orbit**: a halftone planet, orbit, wave ribbons and HUD labels on a dot grid
<img src="docs/wallpapers/dot-orbit.jpg" alt="Dot Orbit" width="100%">

---

## Terminal & prompt

kitty with blur, transparency, cursor trail and rounded powerline tabs. zsh with autosuggestions, syntax highlighting, history search, zoxide, atuin, fzf, eza and bat. A starship prompt whose colours follow the palette.

<img src="docs/looks/terminals.png" alt="kitty palettes" width="100%">

**Prompt styles**: minimal, lean, informative, two-line

<img src="docs/looks/prompts.png" alt="Prompt styles" width="100%">

---

## Install

Two commands on any supported distro:

```bash
git clone https://github.com/schpeterzon/rice-studio.git && cd rice-studio
./setup.sh --shell
```

`setup.sh` detects your distro, shows what is missing and asks before installing anything with your package manager. Then it installs Rice Studio into your home folder (no root needed for the app itself) and adds it to the app menu. **It does not change your desktop, terminal or shell settings.** That only happens when you apply a preset, and a restore point is saved first.

On first launch Rice Studio saves your current desktop as **“My desktop (original)”**, so you can always return to it.

| Option | What it does |
|---|---|
| `./setup.sh` | the app and what it needs (GTK 4, libadwaita, Qt `qdbus`, kitty, Fira Code, Nerd Font symbols) |
| `./setup.sh --shell` | also zsh + autosuggestions, syntax highlighting, history search, starship, zoxide, atuin, fzf, eza, bat, fastfetch |
| `./setup.sh --corners` | also the [KWin Rounded Corners](https://github.com/matinlotfali/KDE-Rounded-Corners) effect, so windows are rounded even without a title bar |
| `./setup.sh --yes` | don't ask before installing packages |
| `./setup.sh --uninstall` | remove the app (presets and restore points are kept) |

### Supported systems

| Distro | Packages from | Status |
|---|---|---|
| **CachyOS**, Arch, EndeavourOS, Manjaro, Garuda | `pacman` | tested on CachyOS |
| **Bazzite**, Kinoite, Aurora (image-based) | built into the image + Homebrew for CLI tools | tested on Bazzite |
| Fedora KDE | `dnf` (starship via its installer) | should work |
| Kubuntu, KDE neon, Debian | `apt` (libadwaita 1.7+ needed, so Ubuntu 25.04 or newer) | should work |
| openSUSE Tumbleweed | `zypper` | should work |

Everything is per user: the app goes to `~/.local/share/rice-studio` and `~/.local/bin/rice-studio`. The login shell is never changed; kitty starts zsh, so CachyOS's default fish or Bazzite's bash stay as they are.

<details>
<summary><b>Manual install (CachyOS / Arch)</b></summary>

```bash
sudo pacman -S --needed python-gobject python-cairo gtk4 libadwaita qt6-tools kconfig kitty \
     ttf-nerd-fonts-symbols-mono ttf-fira-code
# optional terminal tools
sudo pacman -S --needed zsh zsh-autosuggestions zsh-syntax-highlighting zsh-history-substring-search \
     starship zoxide atuin fzf eza bat fastfetch
studio/install.sh
```
</details>

### Requirements

- KDE Plasma 6 (Wayland or X11). Uses `kwriteconfig6`, `plasma-apply-*` and Qt's `qdbus` (`qdbus6` on Arch, `qdbus-qt6` on Fedora)
- Python 3 with PyGObject, GTK 4 and libadwaita 1.7 or newer
- kitty and a Nerd Font symbol font (`Symbols Nerd Font Mono`) for prompt icons

### Command line

```text
rice-studio                         open the app
rice-studio list                    list presets (* = in use)
rice-studio apply NAME [--no-layout] [--only=wallpaper,theme,terminal,shell,layout]
rice-studio snapshot NAME           save the current desktop as a preset
rice-studio restore                 go back to the latest restore point
rice-studio restore-points          list restore points
```

### Try the terminal look without changing anything

```bash
bin/rice-try night      # day | night | neutral-moss | neutral-slate
```

This opens one kitty window with the full kitty + zsh + starship setup, running from a temp folder that is deleted when you close it.

---

### Rounded corners and the title bar

kitty can't round its own window; KDE draws the corners:

- **Title bar on**: the window theme (Breeze, WhiteSur…) draws the title bar and rounds its corners.
- **Border**: with the effect installed, the border is the effect's outline and follows the rounded corners. Without it, kitty draws a square border around its own window.
- **Any radius, title bar or not**: the KWin **Rounded Corners** effect. It rounds every window, not just kitty. Install it with `./setup.sh --corners`, or use the **Install…** button in *Customize → Terminal → Window shape*.
  - CachyOS: `sudo pacman -S kwin-effect-rounded-corners` · Arch: AUR `kwin-effect-rounded-corners-git`
  - Fedora: COPR `matinlotfali/KDE-Rounded-Corners` · Bazzite: layered with `rpm-ostree` from the same COPR (reboot needed; it is built per KWin version, so a KWin update can be held back until the effect catches up)

---

## Window managers

Configs for tiling setups that use the same palettes and wallpapers, in [`wm/`](wm):

| | |
|---|---|
| **KWin + Krohnkite** | Tiling inside Plasma; keep all widgets. See [`wm/kwin-krohnkite.md`](wm/kwin-krohnkite.md). |
| **niri** | Scrollable tiling, ideal for an ultrawide. [`wm/niri.kdl`](wm/niri.kdl) |
| **Hyprland** | Master layout with a centred master on the ultrawide. [`wm/hyprland.conf`](wm/hyprland.conf) |

---

## Repository layout

```text
rice-studio/
├── studio/                 Rice Studio app (GTK4 / libadwaita, Python)
│   ├── ricestudio/         core.py (presets, apply, snapshots) · render.py (previews) · app.py (UI)
│   ├── bin/rice-studio     launcher + CLI
│   └── install.sh          per-user app install (setup.sh calls this)
├── wallpapers/             day · night · neutral-moss · neutral-slate · extra · minimal · detailed
├── generators/             Python scripts that render every wallpaper
├── kitty/                  kitty.conf + four colour themes
├── zsh/.zshrc              zsh setup
├── starship/               prompt with four palettes
├── wm/                     niri, Hyprland and Krohnkite configs
├── bin/                    rice-theme, rice-try, rice-backup, rice-restore (script-only setup)
├── systemd/                timer for the script-only day/night switching
├── configurator/           standalone HTML demo (open index.html in a browser)
├── setup.sh                one-step installer for every supported distro
└── install-scripts-only.sh the older script-only setup (no app)
```

### Regenerate the wallpapers

```bash
python3 -m venv .venv && .venv/bin/pip install numpy scipy pillow
.venv/bin/python generators/minimal.py   out/minimal
.venv/bin/python generators/dot_orbit.py out/detailed
.venv/bin/python generators/generative.py aurora out/extra   # aurora|dunes|flow|planet|liquid|topo
python3 generators/themes.py out/themes                       # needs ImageMagick (rsvg)
```

---

## How safe is it?

- **Restore point before every apply.** Everything is captured: wallpapers, colours, panels, widgets, kitty and shell files.
- **Undo** appears right after applying; `rice-studio restore` does the same from a terminal.
- Your login shell is never changed. kitty starts zsh, and bash stays the login shell (safe on immutable distros).
- Applying a preset with panels restarts the Plasma shell for a second or two.

<div align="center"><sub>Tested with KDE Plasma 6 on Bazzite and CachyOS.</sub></div>

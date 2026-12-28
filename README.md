<img src="docs/art/hero.svg" width="100%" alt="Rice Studio, in letters made of dots. Beside the name a dotted planet turns, a glowing dot runs along its orbit, and every few seconds another world takes its place.">

### One click to a new desktop. One click back.

Rice Studio is a desktop app for KDE Plasma 6. A look holds the whole thing: wallpapers, lock screen, colours, icons, fonts, sounds, panels, widgets, terminal, prompt and fetch. Applying one saves a restore point first, so you can try anything and lose nothing.

[Start](#start) · [Four looks](#the-four-looks) · [Make it yours](#make-it-yours) · [Undo](#undo) · [Live wallpapers](#live-ascii-wallpapers) · [Wallpapers](#wallpapers) · [Fetch](#fetch) · [Terminal](#terminal-and-prompt) · [Reference](#reference)

<p>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/studio/apply-still.webp">
  <img src="docs/studio/apply.webp" width="100%" alt="A Plasma desktop with Rice Studio, a file manager and a terminal open. The pointer looks through Slate, Moss and Day and presses Apply. Wallpaper, panel, windows, icons and terminal all turn light. One click on Undo, and the dark desktop from before is back.">
</picture>
<br><sub>A real Plasma desktop, with only the waiting cut short. Orbit, the look it starts from, was made in Rice Studio out of the Dot Orbit wallpaper and one accent colour.</sub>
</p>

## <a href="#start"><img src="docs/art/mark-1.svg" width="30" height="30" align="absmiddle" alt=""></a>&nbsp;Start

```bash
git clone https://github.com/schpeterzon/rice-studio.git && cd rice-studio
./setup.sh --shell
```

The script shows what is missing and asks before it installs anything. The app itself lives in your home folder. Your desktop stays exactly as it is until you press **Apply**.

Tested on CachyOS and Bazzite, and written for other Arch systems, Fedora KDE, Kubuntu and openSUSE too.

**Only curious?** `bin/rice-try night` opens one kitty window with the complete terminal setup and touches none of your files. Close it and it is gone. It needs kitty and zsh.

## <a href="#the-four-looks"><img src="docs/art/mark-2.svg" width="30" height="30" align="absmiddle" alt=""></a>&nbsp;The four looks

Two follow the day, two fit any hour. Each one pairs wallpapers for 16:9, 21:9 and the lock screen with a Plasma colour scheme, a terminal palette and a prompt.

<p>
<img src="docs/looks/night.webp" width="50%" alt="Night, with the palette Lantern Tide: a crescent moon over dark blue ridges, black windows, blue accents"><img
src="docs/looks/day.webp" width="50%" alt="Day, with the palette Fjord Morning: a pale sun over a misty fjord, white windows, blue-grey accents">
<img src="docs/looks/moss.webp" width="50%" alt="Moss, with the palette Moss and Stone: a stone-coloured moon on deep green, green windows and icons"><img
src="docs/looks/slate.webp" width="50%" alt="Slate, with the palette Slate Bauhaus: Bauhaus shapes in sand, rust and slate blue, dark grey windows">
</p>

**Night** is true black for OLED screens, with a cool blue accent. **Day** is light and airy, fjord blues on Breeze Light. **Moss** keeps to muted greens and stone. **Slate** puts warm sand on slate, with Bauhaus shapes.

## <a href="#make-it-yours"><img src="docs/art/mark-3.svg" width="30" height="30" align="absmiddle" alt=""></a>&nbsp;Make it yours

Rice Studio draws every look on your own monitors, with its wallpapers, panels and terminal. Open *Customize* and the picture follows each choice, long before anything touches your desktop.

<p>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/studio/editor-still.webp">
  <img src="docs/studio/editor.webp" width="100%" alt="Customizing a look: one click on a ready-made one changes wallpaper, terminal, prompt and fetch at once, one more changes the accent colour. A click on the logo in the picture opens its settings, where a font turns it into a word. Last, one switch turns the panel and windows light, then dark again">
</picture>
</p>

**In a hurry?** Depths, Energy, Hell, Neptune and Glass are ready-made looks. Each is a wallpaper, a terminal, a prompt and a fetch that belong together. One click in *Customize → Look* puts all four into the look you are changing. Its colours, icons and panels stay as they are.

**Light or dark?** One switch on the same page turns colour scheme, panels, icons and window borders together. Once applied, open windows follow, KDE and GTK alike. Wallpaper and terminal stay as they are.

### Sixteen palettes, or your own

One palette colours the terminal, its tabs and the prompt. Start from any of these and fine-tune it.

<p>
<img src="docs/art/palettes.svg" width="100%" alt="Palettes: Lantern Tide, Fjord Morning, Moss and Stone, Slate Bauhaus, Depths, Energy, Hell, Neptune, Glass, Catppuccin Mocha, Tokyo Night, Gruvbox Dark, Nord, Everforest, Kanagawa, Rose Pine Dawn, and your own colours">
</p>

### What else it does

- **Starts with what you have.** *Save this desktop* keeps it all, your kitty and zsh files byte for byte.
- **Knows your monitors.** One wallpaper for each screen, in 21:9 where the screen is an ultrawide.
- **Works with global themes.** WhiteSur, Breeze or any other, with its panel layout if you like.
- **Keeps other people’s rices.** Installed one? Save it as a look, with its fonts, sounds, widgets and programs, and switch between it and your own desktop.
- **Shapes your windows.** Opacity at rest and while moving, blur, wobble, corners, border, title bar.
- **Travels.** Pictures, live wallpapers, themes and widgets come along to your next computer.
- **Updates itself.** It shows what is new on GitHub and installs it with a click.

### Let the clock do it, or go back in time

Switch looks at set times of the day, and return to any earlier state of your desktop whenever you like.

<p>
<img src="docs/studio/schedule.webp" width="50%" alt="The Schedule page: a dial of the day with Day at 07:00, Slate at 17:00 and Night at 21:00"><img
src="docs/studio/restore.webp" width="50%" alt="The Restore points page: a picture of an earlier desktop, what it was made of, and a row of planets, one for each point">
</p>

## <a href="#undo"><img src="docs/art/mark-4.svg" width="30" height="30" align="absmiddle" alt=""></a>&nbsp;Undo

Trying things is only fun when you can take them back.

- **Before** a look is applied, a restore point saves the wallpapers, lock screen, colours, fonts, sounds, panels, widgets, terminal, shell and fetch.
- **Right after**, *Undo* is one click in the app, or `rice-studio restore` in a terminal.
- **Later**, go back to any of the last 25. Star one to keep it for good.
- **Always**, *My desktop (original)* is the desktop you had before the first launch.
- **Even when it wasn’t Rice Studio.** When another rice’s installer or a global theme changes your desktop, Rice Studio notices, keeps the desktop from before and asks: go back, or save the new one as a look?

Your login shell is never changed, and lines you added to your `.zshrc` stay when you apply a look. The panels disappear for a second or two on *Undo*, and when a look brings its own: Plasma restarts its shell to load them.

## <a href="#live-ascii-wallpapers"><img src="docs/art/mark-5.svg" width="30" height="30" align="absmiddle" alt=""></a>&nbsp;Live ASCII wallpapers

Fifteen scenes made of nothing but characters. None of them is a video. Every frame is drawn live, so they answer the pointer, your clicks and, if you like, sound.

<p>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/live/live-still.webp">
  <img src="docs/live/live.webp" width="100%" alt="Live wallpapers on a Plasma desktop: an eye follows the pointer, northern lights sway, green characters fall around the pointer, and the pointer trails fire">
</picture>
</p>

<p>
<img src="docs/live/scenes.webp" width="100%" alt="All fifteen scenes: eye, valley, rain, plasma, warp, tide, ember, field, lake, aurora, pines, meadow, ocean, dunes and snowfall, and a picture turned into characters">
</p>

### Your pictures move too

*Turn into characters…* takes a picture, GIF or video and draws it in letters, in its own colours or as a green, amber, ice, monochrome or sunset terminal. Make the characters smaller for a finer picture, or larger for a rougher one, whenever you like. It ripples under the pointer like the built-in scenes do. Ready-made ASCII videos work as well, for example the [ASCII Landscapes](https://macaroninoodle.itch.io/ascii-landscapes) pack.

```bash
rice-studio live eye                 # any scene, or a video file
rice-studio ascii convert clip.gif   # picture, GIF or video
rice-studio live off                 # back to the wallpaper you had
```

<details>
<summary><b>What each scene does</b></summary>
<br>

| Scene | What it does |
|:--|:--|
| **Eye** | Follows the pointer and blinks. The pupil narrows as you come close and widens with sound. |
| **Valley** | Sunset mountains, clouds and swaying grass. Birds scatter from the pointer. |
| **Rain** | Falling characters that part around the pointer. |
| **Plasma** | A colour field. Waves spread from the pointer and from every click. |
| **Warp** | Stars flying towards the pointer, faster when you move. |
| **Tide** | A moonlit sea. The moon follows the pointer, clicks splash. |
| **Ember** | Fire, and the pointer leaves flames behind. |
| **Field** | A flow field that swirls around the pointer. A click scatters it. |
| **Lake** | Snowy peaks over still water. The pointer drags ripples, a click drops a stone or shoots a star. |
| **Aurora** | Northern lights that lean towards the pointer. A click sends a pulse through them. |
| **Pines** | A forest at dusk. Fireflies gather around the pointer until you click. |
| **Meadow** | Rolling hills and a lone tree. Grass bends away, a click sends a gust. |
| **Ocean** | Waves on a beach at sunset. The sun follows the pointer. |
| **Dunes** | A desert under the Milky Way, lit from the pointer’s side. Clicks shoot stars. |
| **Snowfall** | A lit cabin in the mountains. Snow swirls around the pointer. |

A small Plasma wallpaper plugin hosts the scenes. It only watches the pointer, so desktop icons, menus and selection keep working. While the pointer is over a window, the scene drifts on by itself. *React to sound* listens to the default audio input.

To try the scenes without installing anything, open `studio/data/ascii/engine/index.html` in a browser. The arrow keys change the scene, M turns on the microphone.
</details>

## <a href="#wallpapers"><img src="docs/art/mark-6.svg" width="30" height="30" align="absmiddle" alt=""></a>&nbsp;Wallpapers

Twenty-seven of them, each in 3840 × 2160 and 3440 × 1440, all drawn by the scripts in [`generators/`](generators). Click one to open it in 4K.

<p>
<a href="wallpapers/detailed/dot-orbit-4k.png"><img src="docs/wallpapers/dot-orbit.webp" width="33.33%" alt="Dot Orbit"></a><a
href="wallpapers/detailed/dot-globe-4k.jpg"><img src="docs/wallpapers/dot-globe.webp" width="33.33%" alt="Dot Globe"></a><a
href="wallpapers/detailed/dot-eclipse-4k.jpg"><img src="docs/wallpapers/dot-eclipse.webp" width="33.33%" alt="Dot Eclipse"></a>
<a href="wallpapers/detailed/dot-radar-4k.jpg"><img src="docs/wallpapers/dot-radar.webp" width="33.33%" alt="Dot Radar"></a><a
href="wallpapers/detailed/dot-signal-4k.jpg"><img src="docs/wallpapers/dot-signal.webp" width="33.33%" alt="Dot Signal"></a><a
href="wallpapers/detailed/dot-turbine-4k.jpg"><img src="docs/wallpapers/dot-turbine.webp" width="33.33%" alt="Dot Turbine"></a>
<a href="wallpapers/detailed/dot-skyline-4k.jpg"><img src="docs/wallpapers/dot-skyline.webp" width="33.33%" alt="Dot Skyline"></a><a
href="wallpapers/detailed/dot-station-4k.jpg"><img src="docs/wallpapers/dot-station.webp" width="33.33%" alt="Dot Station"></a><a
href="wallpapers/detailed/dot-terrain-4k.jpg"><img src="docs/wallpapers/dot-terrain.webp" width="33.33%" alt="Dot Terrain"></a>
</p>

<p>
<a href="wallpapers/night/desktop-4k.png"><img src="docs/wallpapers/night.webp" width="16.66%" alt="Night"></a><a
href="wallpapers/day/desktop-4k.png"><img src="docs/wallpapers/day.webp" width="16.66%" alt="Day"></a><a
href="wallpapers/neutral-moss/desktop-4k.png"><img src="docs/wallpapers/moss.webp" width="16.66%" alt="Moss"></a><a
href="wallpapers/neutral-slate/desktop-4k.png"><img src="docs/wallpapers/slate.webp" width="16.66%" alt="Slate"></a><a
href="wallpapers/extra/aurora-4k.jpg"><img src="docs/wallpapers/aurora.webp" width="16.66%" alt="Aurora"></a><a
href="wallpapers/extra/dunes-4k.jpg"><img src="docs/wallpapers/dunes.webp" width="16.66%" alt="Dunes"></a>
<a href="wallpapers/extra/flow-4k.jpg"><img src="docs/wallpapers/flow.webp" width="16.66%" alt="Flow"></a><a
href="wallpapers/extra/liquid-4k.jpg"><img src="docs/wallpapers/liquid.webp" width="16.66%" alt="Liquid"></a><a
href="wallpapers/extra/planet-4k.jpg"><img src="docs/wallpapers/planet.webp" width="16.66%" alt="Planet"></a><a
href="wallpapers/extra/topo-4k.jpg"><img src="docs/wallpapers/topo.webp" width="16.66%" alt="Topo"></a><a
href="wallpapers/minimal/arc-4k.png"><img src="docs/wallpapers/arc.webp" width="16.66%" alt="Arc"></a><a
href="wallpapers/minimal/dot-grid-4k.png"><img src="docs/wallpapers/dot-grid.webp" width="16.66%" alt="Dot Grid"></a>
<a href="wallpapers/minimal/horizon-4k.png"><img src="docs/wallpapers/horizon.webp" width="16.66%" alt="Horizon"></a><a
href="wallpapers/minimal/peak-4k.png"><img src="docs/wallpapers/peak.webp" width="16.66%" alt="Peak"></a><a
href="wallpapers/minimal/retro-sun-4k.png"><img src="docs/wallpapers/retro-sun.webp" width="16.66%" alt="Retro Sun"></a><a
href="wallpapers/minimal/split-4k.png"><img src="docs/wallpapers/split.webp" width="16.66%" alt="Split"></a><a
href="wallpapers/minimal/two-circles-4k.png"><img src="docs/wallpapers/two-circles.webp" width="16.66%" alt="Two Circles"></a><a
href="wallpapers/minimal/waves-4k.png"><img src="docs/wallpapers/waves.webp" width="16.66%" alt="Waves"></a>
</p>

The gallery in Rice Studio also lists every wallpaper that System Settings knows, and any picture of your own.

## <a href="#fetch"><img src="docs/art/mark-7.svg" width="30" height="30" align="absmiddle" alt=""></a>&nbsp;Fetch

Your system info, with a logo that arrives in style.

<p>
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/fetch/fetch-still.webp">
  <img src="docs/fetch/fetch.webp" width="100%" alt="rice-fetch in a terminal: a ringed planet appears out of random characters, then an eye, a mountain and the word rice, each next to the system info in a different layout">
</picture>
</p>

The **Fetch** page builds it with a live preview:

- **Ready-made.** Five themes, eighteen logos (cats, Tux, CachyOS, a burning skull, Neptune…) and fifteen fonts for your own word. Click one, then change whatever you like. The fonts are [free to share](studio/data/fetch/fonts/LICENSES.txt).
- **Logo.** Eight shapes, any word in any font, a picture, a GIF, or your distro’s own logo. Drawn in blocks, braille dots or plain characters, in one colour, a gradient or the original colours.
- **Animation.** Decode, scan line, rain, glitch, typewriter, shimmer, colour wave, pulse, or the GIF’s own frames.
- **Info.** Twenty-one lines to choose from, five layouts, your own icons, labels and order.
- **New terminals.** Greet you with the animated logo, a still one, or nothing at all.
- **In a look.** *Customize → Fetch* gives a look its own fetch. Looks without one leave yours alone.

```bash
rice-fetch                  # play it now, --loop keeps it moving
rice-studio fetch restore   # bring back your old fastfetch config
rice-studio fetch apply --logo text:HELLO --style braille --effect decode --layout panel
```

## <a href="#terminal-and-prompt"><img src="docs/art/mark-8.svg" width="30" height="30" align="absmiddle" alt=""></a>&nbsp;Terminal and prompt

The terminal is kitty, with blur, transparency, a cursor trail and rounded tabs. The shell is zsh, with suggestions, syntax highlighting, history search, zoxide, atuin, fzf, eza and bat. The prompt is starship. It comes in four sizes and takes its colours from the palette.

<p>
<img src="docs/prompts/minimal.webp" width="50%" alt="Minimal prompt: folder, branch and a small arrow"><img
src="docs/prompts/lean.webp" width="50%" alt="Lean prompt">
<img src="docs/prompts/informative.webp" width="50%" alt="Informative prompt on two lines"><img
src="docs/prompts/two-line.webp" width="50%" alt="Two-line prompt with a connecting bracket">
</p>

## <a href="#reference"><img src="docs/art/mark-9.svg" width="30" height="30" align="absmiddle" alt=""></a>&nbsp;Reference

<details>
<summary><b>Install options</b></summary>
<br>

`./setup.sh` alone installs the app and what it needs: GTK 4, libadwaita, WebKitGTK, kitty, Fira Code and the Nerd Font symbols. Add any of these:

| Option | What it does |
|:--|:--|
| `--shell` | also installs zsh with its plugins, starship, zoxide, atuin, fzf, eza, bat and fastfetch |
| `--corners` | also installs the [Rounded Corners](https://github.com/matinlotfali/KDE-Rounded-Corners) effect for KWin, or builds it again after a KWin update |
| `--no-ascii` | leaves out what live wallpapers, the converter and Fetch logos need |
| `--yes` | installs the packages without asking |
| `--uninstall` | removes the app and keeps your looks and restore points |

The app is installed for your user only, in `~/.local/share/rice-studio` and `~/.local/bin/rice-studio`.

By hand on Arch or CachyOS:

```bash
sudo pacman -S --needed python-gobject python-cairo gtk4 libadwaita webkitgtk-6.0 \
     qt6-tools kconfig kitty ttf-nerd-fonts-symbols-mono ttf-fira-code
# live wallpapers, the converter and Fetch logos
sudo pacman -S --needed python-pillow ffmpeg qt6-webengine qt6-multimedia
# terminal tools
sudo pacman -S --needed starship zoxide atuin fzf eza bat fastfetch \
     zsh zsh-autosuggestions zsh-syntax-highlighting zsh-history-substring-search
studio/install.sh
```
</details>

<details>
<summary><b>Supported systems</b></summary>
<br>

| System | Packages from | Status |
|:--|:--|:--|
| **CachyOS**, Arch, EndeavourOS, Manjaro, Garuda | `pacman` | tested on CachyOS |
| **Bazzite**, Kinoite, Aurora | the image itself, Homebrew for the terminal tools | tested on Bazzite |
| Fedora KDE | `dnf`, starship from its own installer | should work |
| Kubuntu, KDE neon, Debian | `apt`, needs libadwaita 1.7, so Ubuntu 25.04 or newer | should work |
| openSUSE Tumbleweed | `zypper` | should work |

- KDE Plasma 6, on Wayland or X11
- Python 3 with PyGObject, GTK 4 and libadwaita 1.7 or newer
- WebKitGTK 6.0 for the window. Without it, Rice Studio opens a simpler window that can do the same. The installer does not add it on Bazzite and other systems that come as an image.
- kitty, and Symbols Nerd Font Mono for the icons in the prompt
- For live wallpapers, the converter and Fetch logos: Qt WebEngine, Qt Multimedia, Pillow and ffmpeg

Some systems do not package every terminal tool. The shell setup works without the missing ones.
</details>

<details>
<summary><b>Command line</b></summary>
<br>

On the command line, a look is called a preset.

```text
rice-studio                         open the app
rice-studio list                    list presets (* = in use)
rice-studio apply NAME              apply a preset
            --no-layout             … but leave panels and widgets alone
            --only=wallpaper,theme,system,layout,terminal,shell,fetch
                                    … or only some parts (system: fonts, sounds, effects, …)
rice-studio snapshot NAME           save the current desktop as a preset
rice-studio restore                 go back to the latest restore point
rice-studio restore-points          list restore points
rice-studio check                   has something else changed the look? Then keep the desktop from before
rice-studio watch [on|off]          do that by itself in the background

rice-studio live                    list scenes and conversions
rice-studio live NAME               use a scene, a conversion or a video file
            --screen 2 --size 16 --fps 30 --auto 300 --audio --color amber
rice-studio live off                back to the wallpaper you had
rice-studio ascii convert FILE      turn a picture, GIF or video into characters
            --name NAME --fps 12 --seconds 10 --play

rice-studio fetch apply             build the fastfetch logo and info lines
            --logo shape:orbit | text:WORD | image:PATH | distro | none
            --style blocks | braille | ascii        --rows 10
            --effect decode | scan | rain | glitch | typewriter
                     shimmer | wave | pulse | gif | none
            --layout box | tree | panel | lines | minimal
rice-studio fetch restore           bring back your old fastfetch config
rice-fetch [--loop]                 fastfetch with the animated logo

rice-studio corners [--check]       install or rebuild the effect for rounded corners, or only look
rice-studio update [--check]        update from GitHub, or only look
```
</details>

<details>
<summary><b>Updates</b></summary>
<br>

Rice Studio looks at GitHub when it starts. If the branch you installed from has new commits, it tells you at the bottom left. Click there to read what is new and install it. *Look for updates* in the menu does the same at any time, and you can turn off the check at start there.

- It uses the folder you ran `setup.sh` in. If that folder is gone, the new version is downloaded from GitHub instead.
- A clean checkout is moved forward and installed. If you changed files in it, the new version is installed from a temporary copy and your folder stays as it is.
- Looks, restore points and settings are kept. If the live wallpaper plugin changed, Plasma loads it after a restart or the next login.
</details>

<details>
<summary><b>Looks from elsewhere</b></summary>
<br>

The installer of another rice, or a global theme from System Settings, changes your desktop without Rice Studio. When a new look comes in that way, the desktop from before it is kept as a restore point, and the app asks what you want:

- **Go back** puts back wallpapers, colours, icons, fonts, sounds, panels, widgets, terminal and shell, and also the splash screen, window effects, shortcuts and app style. Programs that belong to the look are stopped. Other settings you changed in the meantime stay.
- **Save as a look** keeps it with everything it needs: themes, icons, widgets, effects and programs. You can switch to it later, even after it has been uninstalled.
- **Keep it and don’t ask again**, behind the three dots, leaves everything as it is.

Rice Studio looks in the background, a minute or two after the last change. You can turn that off in the menu (*Notice changes from outside*), or with `rice-studio watch off`. It then only looks while you use it.

- **Files stay.** Going back turns a look off. Its files stay on your computer until you run its own uninstaller.
- **Your account only.** The login screen and other things that need an administrator password are not saved and not put back.
- **Looks with programs.** A saved look can contain programs. When they aren’t on your computer, the app lists them before it installs them. Only apply such a look if you trust where it comes from.
- **Before you share one**, look through its folder in `~/.local/share/rice-studio/presets`. Some rices keep notes about your earlier desktop among their files.
</details>

<details>
<summary><b>Rounded corners and the title bar</b></summary>
<br>

kitty cannot round its own window, so KDE draws the corners.

- **With a title bar**, the window theme draws it and rounds its corners.
- **Any radius, with or without a title bar**, needs the [Rounded Corners](https://github.com/matinlotfali/KDE-Rounded-Corners) effect. It rounds every window, not only kitty, and its outline is used for the coloured border. Install it with `./setup.sh --corners` or from *Customize → Terminal*.
- **Without the effect**, kitty draws a square border around its own window.

KWin only loads an effect that was built for exactly its own version. **After a KWin update, windows are square again until the effect has been rebuilt.** Rice Studio tells you when that is the case: click *Rebuild*, or run `rice-studio corners`. It takes a minute or two, and the corners come back without logging out.

- **Arch and CachyOS**: built on your computer from `kwin-effect-rounded-corners` in the AUR, with `paru` or `yay` (on CachyOS, paru is installed first when neither is there). The ready-made package in CachyOS’s repository can be behind CachyOS’s own KWin, so it isn’t used.
- **Fedora and Bazzite**: from the COPR `matinlotfali/KDE-Rounded-Corners`. On Bazzite it is layered with `rpm-ostree` and needs a reboot.

Maximised and full-screen windows stay square. With blur turned on, a faint square of it stays visible behind each corner.
</details>

<details>
<summary><b>Tiling: Krohnkite, niri and Hyprland</b></summary>
<br>

Configs that use the same palettes and wallpapers are in [`wm/`](wm):

- [`wm/kwin-krohnkite.md`](wm/kwin-krohnkite.md): tiling inside Plasma, with all your widgets
- [`wm/niri.kdl`](wm/niri.kdl): scrollable tiling, ideal for an ultrawide
- [`wm/hyprland.conf`](wm/hyprland.conf): a master layout, centred on the ultrawide
</details>

<details>
<summary><b>What is in this repository</b></summary>
<br>

```text
rice-studio/
├── studio/                 Rice Studio (Python, GTK 4, WebKitGTK)
│   ├── ricestudio/         core.py (presets, restore points) · render.py (previews)
│   │                       live.py · asciiart.py · fetch.py · app_ascii.py
│   │                       looks.py (ready-made looks, fetch logos and fonts) · lightdark.py
│   │                       details.py (fonts, sounds, effects, programs) · watch.py (looks from elsewhere)
│   │                       rawconf.py (KDE's settings files) · shellrc.py (your own .zshrc lines)
│   │                       webapp.py · webdata.py · web/ (the window and its fonts) · app.py (the simpler one)
│   ├── data/ascii/         engine/ (draws the scenes) · plasma/ (the wallpaper plugin)
│   ├── data/icons/         the app icon
│   ├── data/fetch/         logos/ · fonts/ (for the ready-made fetches)
│   ├── bin/                rice-studio (app and command line) · rice-fetch
│   └── install.sh          installs the app for your user, called by setup.sh
├── wallpapers/             the four looks · extra · minimal · detailed, in 4K and 21:9
├── generators/             the scripts that draw the wallpapers and the art on this page
├── kitty/ zsh/ starship/   terminal, shell and prompt
├── wm/                     Krohnkite, niri and Hyprland
├── bin/ systemd/           rice-try, and the older setup without the app
├── configurator/           a small mixer as a web page, open index.html in a browser
├── docs/                   the pictures on this page
└── setup.sh                the installer
```
</details>

<details>
<summary><b>Draw the wallpapers yourself</b></summary>
<br>

```bash
python3 -m venv .venv && .venv/bin/pip install numpy scipy pillow
.venv/bin/python generators/minimal.py out/minimal
.venv/bin/python generators/dot_orbit.py out/detailed
.venv/bin/python generators/dot_series.py out/detailed      # or name some: signal radar
.venv/bin/python generators/generative.py aurora out/extra  # dunes flow planet liquid topo
python3 generators/themes.py out/themes                     # needs ImageMagick
```

`generators/readme_art.py` draws the title, the small planets, the palettes and the footer of this page. It also needs `fonttools` and `brotli`.
</details>

<details>
<summary><b>Licence and credits</b></summary>
<br>

Rice Studio is free software under the [MIT licence](LICENSE), and so are its wallpapers, live scenes and pixel art. Some parts come from others:

- **Fonts** keep their own licences. The window uses Geist, Instrument Sans, JetBrains Mono and the Nerd Font symbols ([list](studio/ricestudio/web/fonts/LICENSES.txt)), the text logos fifteen more ([list](studio/data/fetch/fonts/LICENSES.txt)).
- **Palettes**: [Catppuccin](https://github.com/catppuccin/catppuccin), [Tokyo Night](https://github.com/tokyo-night/tokyo-night-vscode-theme), [Gruvbox](https://github.com/morhetz/gruvbox), [Nord](https://github.com/nordtheme/nord), [Everforest](https://github.com/sainnhe/everforest), [Kanagawa](https://github.com/rebelot/kanagawa.nvim) and [Rosé Pine](https://github.com/rose-pine/rose-pine-theme) were made by their authors.
- **Tux** is drawn after the penguin Larry Ewing made with The GIMP.
- **The CachyOS logo** belongs to [CachyOS](https://cachyos.org). Rice Studio is not part of CachyOS or KDE.
</details>

<p>
<br>
<img src="docs/art/foot.svg" width="100%" alt="The edge of the planet, with its orbit and the glowing dot.">
<br><sub>Tested with KDE Plasma 6 on CachyOS and Bazzite.</sub>
</p>

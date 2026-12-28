#!/usr/bin/env bash
# Installs Rice Studio for this user. Changes no desktop or terminal settings: it only adds the app, its wallpapers,
# a menu entry and a check that runs when something else changes your look. Remove with ./uninstall.sh
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
APPDATA="$HOME/.local/share/rice-studio"
mkdir -p "$APPDATA/app" "$HOME/.local/bin" "$HOME/.local/share/applications"
rm -rf "$APPDATA/app/ricestudio" "$APPDATA/app/data"
cp -r "$SRC/ricestudio" "$SRC/data" "$APPDATA/app/"
find "$APPDATA/app" -name __pycache__ -prune -exec rm -rf {} +
# remember what was installed, so the app can tell when GitHub has something newer (Menu > Check for updates)
ROOT="$(cd "$SRC/.." && pwd)"
if git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  : "${RICE_STUDIO_COMMIT:=$(git -C "$ROOT" rev-parse HEAD)}"
  : "${RICE_STUDIO_BRANCH:=$(git -C "$ROOT" rev-parse --abbrev-ref HEAD)}"
  : "${RICE_STUDIO_SOURCE:=$ROOT}"
fi
python3 - "$APPDATA/app/version.json" "${RICE_STUDIO_COMMIT:-}" "${RICE_STUDIO_BRANCH:-}" "${RICE_STUDIO_SOURCE:-}" \
          "${RICE_STUDIO_REPO:-schpeterzon/rice-studio}" <<'PY'
import json, sys, datetime
path, commit, branch, source, repo = sys.argv[1:6]
json.dump({"commit": commit, "branch": branch or "main", "source": source, "repo": repo,
           "installed": datetime.datetime.now().isoformat(timespec="seconds")}, open(path, "w"), indent=2)
PY
if [[ -d "$SRC/../wallpapers" ]]; then
  echo "Copying wallpapers…"
  mkdir -p "$APPDATA/wallpapers"
  cp -r "$SRC/../wallpapers/." "$APPDATA/wallpapers/"
  rm -f "$APPDATA/wallpapers/minimal/palettes.json"
fi
install -m 755 "$SRC/bin/rice-studio" "$HOME/.local/bin/rice-studio"
install -m 755 "$SRC/bin/rice-fetch" "$HOME/.local/bin/rice-fetch"
# keep an installed live-wallpaper plugin in step with this version
if [[ -d "$HOME/.local/share/plasma/wallpapers/dev.rice.asciiwallpaper" ]]; then
  "$HOME/.local/bin/rice-studio" live install 2>/dev/null | grep -i restart || true
fi
# the icon, with a simpler drawing for small sizes
ICONS="$HOME/.local/share/icons/hicolor"
install -Dm644 "$SRC/data/icons/dev.rice.Studio.svg" "$ICONS/scalable/apps/dev.rice.Studio.svg"
for s in 16 22 24 32; do install -Dm644 "$SRC/data/icons/dev.rice.Studio-small.svg" "$ICONS/${s}x$s/apps/dev.rice.Studio.svg"; done
touch "$ICONS"      # programs that are already running look again
cat > "$HOME/.local/share/applications/dev.rice.Studio.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Rice Studio
GenericName=Desktop Looks
Comment=Change, preview and save whole-desktop themes: wallpapers, colours, panels, widgets, terminal and prompt
Exec=$HOME/.local/bin/rice-studio
Icon=dev.rice.Studio
Categories=Settings;DesktopSettings;Qt;GTK;
Keywords=theme;wallpaper;rice;kitty;zsh;panel;widgets;preset;
StartupNotify=true
DESK
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
# The older rice-theme timer would fight with Rice Studio's schedule
systemctl --user disable --now rice-theme.timer 2>/dev/null || true
# keep new terminals on the Fetch tab's choice when an older Rice Studio ~/.zshrc runs plain fastfetch
if grep -q "Rice Studio" "$HOME/.zshrc" 2>/dev/null; then
  (cd "$APPDATA/app" && python3 -c "from ricestudio import fetch; fetch.install_start_hook(log=lambda m: None)") || true
fi
# remember how the desktop looks now, so there is a way back when something else changes it (off: rice-studio watch off)
"$HOME/.local/bin/rice-studio" watch >/dev/null 2>&1 || true
echo "Rice Studio installed. Open it from the app menu, or run: rice-studio"

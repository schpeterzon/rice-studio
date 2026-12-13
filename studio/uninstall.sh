#!/usr/bin/env bash
# Removes the Rice Studio app. Your presets and restore points are kept unless you pass --all.
set -euo pipefail
systemctl --user disable --now rice-studio.timer 2>/dev/null || true
rm -f ~/.config/systemd/user/rice-studio.{timer,service} ~/.local/bin/rice-studio ~/.local/bin/rice-fetch ~/.local/share/applications/dev.rice.Studio.desktop
# the live-wallpaper plugin stays if a screen still uses it; remove it with: kpackagetool6 -t Plasma/Wallpaper -r dev.rice.asciiwallpaper
rm -rf ~/.local/share/rice-studio/app ~/.local/share/rice-studio/thumbs
if [[ ${1:-} == --all ]]; then rm -rf ~/.local/share/rice-studio ~/.local/state/rice-studio; echo "Removed app, presets and restore points"; else
  echo "App removed. Presets: ~/.local/share/rice-studio/presets, restore points: ~/.local/state/rice-studio/backups"; fi

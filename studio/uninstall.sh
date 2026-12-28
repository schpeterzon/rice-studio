#!/usr/bin/env bash
# Removes the Rice Studio app. Your presets and restore points are kept unless you pass --all.
set -euo pipefail
for unit in rice-studio.timer rice-studio-watch.path; do systemctl --user disable --now $unit 2>/dev/null || true; done
systemctl --user stop rice-studio-watch.service 2>/dev/null || true
rm -f ~/.config/systemd/user/rice-studio.{timer,service} ~/.config/systemd/user/rice-studio-watch.{path,service} ~/.local/bin/rice-studio ~/.local/bin/rice-fetch ~/.local/share/applications/dev.rice.Studio.desktop
rm -f ~/.local/share/icons/hicolor/{scalable,16x16,22x22,24x24,32x32}/apps/dev.rice.Studio.svg
# the live-wallpaper plugin stays if a screen still uses it; remove it with: kpackagetool6 -t Plasma/Wallpaper -r dev.rice.asciiwallpaper
rm -rf ~/.local/share/rice-studio/app ~/.local/share/rice-studio/thumbs
if [[ ${1:-} == --all ]]; then rm -rf ~/.local/share/rice-studio ~/.local/state/rice-studio; echo "Removed app, presets and restore points"; else
  echo "App removed. Presets: ~/.local/share/rice-studio/presets, restore points: ~/.local/state/rice-studio/backups"; fi

#!/usr/bin/env bash
# Script-only version of the rice (no app): fixed day/night/neutral looks switched by a timer.
# Most people want ./setup.sh (the Rice Studio app) instead. Takes a full snapshot first (undo with: rice-restore).
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"; DEST="$HOME/.local/share/rice"; TS=$(date +%Y%m%d-%H%M)
bk() { [[ -e $1 && ! -L $1 ]] && cp -a "$1" "$1.bak-$TS" || true; }

"$SRC/bin/rice-backup"
"$SRC/setup.sh" --shell --no-app
mkdir -p "$DEST" ~/.local/bin ~/.config/kitty ~/.config/systemd/user
cp -r "$SRC/wallpapers" "$SRC/kitty" "$DEST/"
ZSH=$(command -v zsh || ls /home/linuxbrew/.linuxbrew/bin/zsh 2>/dev/null || echo zsh)
bk ~/.config/kitty/kitty.conf;  sed "s|^shell .*|shell                       $ZSH --login|" "$SRC/kitty/kitty.conf" > ~/.config/kitty/kitty.conf
bk ~/.zshrc;                    cp "$SRC/zsh/.zshrc" ~/.zshrc
bk ~/.config/starship.toml;     cp "$SRC/starship/starship.toml" ~/.config/starship.toml
cp "$SRC/bin/rice-theme" "$SRC/bin/rice-backup" "$SRC/bin/rice-restore" ~/.local/bin/
cp "$SRC/systemd/"rice-theme.* ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now rice-theme.timer
FORCE=1 ~/.local/bin/rice-theme "${1:-auto}"
echo "Done. To undo everything: rice-restore"
echo " kitty now starts zsh directly. Bash stays your login shell (safe on every distro)."

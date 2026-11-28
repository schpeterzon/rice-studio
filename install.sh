#!/usr/bin/env bash
# Installs the rice into your home. Takes a full snapshot first (undo with: rice-restore).
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"; DEST="$HOME/.local/share/rice"; TS=$(date +%Y%m%d-%H%M)
bk() { [[ -e $1 && ! -L $1 ]] && cp -a "$1" "$1.bak-$TS" || true; }

"$SRC/bin/rice-backup"
brew install zsh zsh-autosuggestions zsh-syntax-highlighting zsh-history-substring-search starship
mkdir -p "$DEST" ~/.local/bin ~/.config/kitty ~/.config/systemd/user
cp -r "$SRC/wallpapers" "$SRC/kitty" "$DEST/"
bk ~/.config/kitty/kitty.conf;  cp "$SRC/kitty/kitty.conf" ~/.config/kitty/kitty.conf
bk ~/.zshrc;                    cp "$SRC/zsh/.zshrc" ~/.zshrc
bk ~/.config/starship.toml;     cp "$SRC/starship/starship.toml" ~/.config/starship.toml
cp "$SRC/bin/rice-theme" "$SRC/bin/rice-backup" "$SRC/bin/rice-restore" ~/.local/bin/
cp "$SRC/systemd/"rice-theme.* ~/.config/systemd/user/
systemctl --user daemon-reload && systemctl --user enable --now rice-theme.timer
FORCE=1 ~/.local/bin/rice-theme "${1:-auto}"
echo "Done. To undo everything: rice-restore"
echo " kitty now starts zsh directly. Bash stays your login shell (safe on Bazzite)."

#!/usr/bin/env bash
# Rice Studio setup: installs Rice Studio and (optionally) the terminal tools.
#
#   ./setup.sh               app + what it needs
#   ./setup.sh --shell       also zsh, plugins, starship, zoxide, atuin, fzf, eza, bat, fastfetch
#   ./setup.sh --corners     also the KWin Rounded Corners effect (rounded windows, even without a title bar)
#   ./setup.sh --no-ascii    skip the extras for live ASCII wallpapers, the converter and fetch logos
#   ./setup.sh --yes         don't ask before installing packages
#   ./setup.sh --no-app      only packages (used by install-scripts-only.sh)
#   ./setup.sh --uninstall   remove the app (presets and restore points are kept)
#
# Supported: CachyOS, Arch, EndeavourOS, Manjaro (pacman) · Fedora (dnf) · Bazzite, Kinoite, Aurora
# (rpm-ostree + Homebrew) · Kubuntu, KDE neon, Debian (apt) · openSUSE (zypper).
# Your desktop, terminal and shell settings are NOT changed. That only happens when you apply a preset.
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
SHELL_TOOLS=0 YES=0 APP=1 CORNERS=0 ASCII=1
for a in "$@"; do
  case $a in
    --shell) SHELL_TOOLS=1 ;;
    --corners) CORNERS=1 ;;
    --yes|-y) YES=1 ;;
    --no-app) APP=0 ;;
    --no-ascii) ASCII=0 ;;
    --uninstall) exec "$SRC/studio/uninstall.sh" ;;
    -h|--help) sed -n '2,15p' "$0" | grep -v '^set ' | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Unknown option: $a (see --help)"; exit 2 ;;
  esac
done

bold=$'\e[1m' dim=$'\e[2m' green=$'\e[32m' yellow=$'\e[33m' red=$'\e[31m' off=$'\e[0m'
step() { echo "${bold}==>${off} $*"; }
ok()   { echo "  ${green}ok${off} $*"; }
warn() { echo "  ${yellow}!${off} $*"; }
die()  { echo "${red}error:${off} $*" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }

[[ $EUID -ne 0 ]] || die "run this as your normal user, not root (it asks for sudo when needed)"

# ---------------------------------------------------------------- detect system
. /etc/os-release 2>/dev/null || true
NAME_=${PRETTY_NAME:-${NAME:-Linux}}
IDS=" ${ID:-} ${ID_LIKE:-} "
if [[ -e /run/ostree-booted ]]; then PM=ostree
elif have pacman; then PM=pacman
elif have dnf; then PM=dnf
elif have apt-get; then PM=apt
elif have zypper; then PM=zypper
else PM=unknown; fi
step "System: $NAME_ ${dim}(package manager: $PM)${off}"

if [[ ${XDG_CURRENT_DESKTOP:-} != *KDE* ]] && ! pgrep -x plasmashell >/dev/null 2>&1; then
  warn "Rice Studio controls KDE Plasma; this session reports '${XDG_CURRENT_DESKTOP:-unknown}'. Installing anyway."
fi

# ---------------------------------------------------------------- package lists
# App needs: Python GObject + GTK4 + libadwaita + cairo, Qt's qdbus, KDE config tools, a Nerd symbols font, kitty.
case $PM in
  pacman)
    APP_PKGS=(python python-gobject python-cairo gtk4 libadwaita qt6-tools kconfig xdg-user-dirs kitty
              ttf-nerd-fonts-symbols-mono ttf-fira-code)
    SH_PKGS=(zsh zsh-autosuggestions zsh-syntax-highlighting zsh-history-substring-search starship zoxide atuin fzf eza bat fastfetch)
    ASCII_PKGS=(python-pillow ffmpeg qt6-webengine qt6-multimedia)
    INSTALL=(sudo pacman -S --needed)
    [[ $YES == 1 ]] && INSTALL+=(--noconfirm)
    is_installed() { pacman -Qq "$1" >/dev/null 2>&1; } ;;
  dnf)
    APP_PKGS=(python3-gobject python3-cairo gtk4 libadwaita qt6-qttools kf6-kconfig xdg-user-dirs kitty fira-code-fonts)
    SH_PKGS=(zsh zsh-autosuggestions zsh-syntax-highlighting fzf zoxide bat fastfetch)
    ASCII_PKGS=(python3-pillow ffmpeg-free qt6-qtwebengine qt6-qtmultimedia)
    INSTALL=(sudo dnf install)
    [[ $YES == 1 ]] && INSTALL+=(-y)
    is_installed() { rpm -q "$1" >/dev/null 2>&1; } ;;
  apt)
    APP_PKGS=(python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1 qdbus-qt6 xdg-user-dirs kitty fonts-firacode)
    SH_PKGS=(zsh zsh-autosuggestions zsh-syntax-highlighting fzf zoxide bat)
    ASCII_PKGS=(python3-pil ffmpeg qml6-module-qtwebengine qml6-module-qtmultimedia)
    INSTALL=(sudo apt-get install)
    [[ $YES == 1 ]] && INSTALL+=(-y)
    is_installed() { dpkg -s "$1" >/dev/null 2>&1; } ;;
  zypper)
    APP_PKGS=(python3-gobject python3-gobject-cairo typelib-1_0-Gtk-4_0 typelib-1_0-Adw-1 qt6-tools-qdbus kitty fira-code-fonts)
    SH_PKGS=(zsh zsh-autosuggestions zsh-syntax-highlighting fzf zoxide bat starship eza)
    ASCII_PKGS=(python3-Pillow qt6-webengine-imports qt6-multimedia-imports)
    INSTALL=(sudo zypper install)
    [[ $YES == 1 ]] && INSTALL+=(-y)
    is_installed() { rpm -q "$1" >/dev/null 2>&1; } ;;
  ostree)
    # Image-based (Bazzite, Kinoite, Aurora): GTK/libadwaita/kitty, Pillow, ffmpeg and Qt WebEngine ship with the image;
    # CLI tools come from Homebrew.
    APP_PKGS=() ASCII_PKGS=()
    SH_PKGS=(zsh zsh-autosuggestions zsh-syntax-highlighting zsh-history-substring-search starship zoxide atuin fzf eza bat)
    is_installed() { return 0; } ;;
  *) APP_PKGS=(); SH_PKGS=(); ASCII_PKGS=(); is_installed() { return 0; } ;;
esac

install_pkgs() {  # $1 = label, rest = packages
  local label=$1; shift
  local missing=()
  for p in "$@"; do is_installed "$p" || missing+=("$p"); done
  if [[ ${#missing[@]} -eq 0 ]]; then ok "$label already installed"; return; fi
  echo "  needs: ${missing[*]}"
  if [[ $YES == 0 ]]; then
    read -r -p "  Install them now with ${INSTALL[0]} ${INSTALL[1]}? [Y/n] " r
    [[ ${r:-y} =~ ^[Yy] ]] || { warn "skipped, some features may not work"; return; }
  fi
  "${INSTALL[@]}" "${missing[@]}"
}

brew_shell_tools() {
  local BREW=/home/linuxbrew/.linuxbrew/bin/brew
  if [[ ! -x $BREW ]]; then
    warn "Homebrew not found. On image-based systems the CLI tools come from Homebrew: https://brew.sh"
    return
  fi
  local missing=()
  for p in "${SH_PKGS[@]}"; do "$BREW" list --formula "$p" >/dev/null 2>&1 || missing+=("$p"); done
  [[ ${#missing[@]} -eq 0 ]] && { ok "terminal tools already installed"; return; }
  echo "  needs (Homebrew): ${missing[*]}"
  "$BREW" install "${missing[@]}"
}

# ---------------------------------------------------------------- install packages
if [[ $APP == 1 && ${#APP_PKGS[@]} -gt 0 ]]; then
  step "App dependencies"
  install_pkgs "app dependencies" "${APP_PKGS[@]}"
fi

if [[ $APP == 1 && $ASCII == 1 && ${#ASCII_PKGS[@]} -gt 0 ]]; then
  step "Live ASCII wallpapers, picture/video converter and fetch logos"
  install_pkgs "ASCII extras" "${ASCII_PKGS[@]}"
fi

if [[ $SHELL_TOOLS == 1 ]]; then
  step "Terminal tools"
  if [[ $PM == ostree ]]; then brew_shell_tools
  elif [[ ${#SH_PKGS[@]} -gt 0 ]]; then
    install_pkgs "terminal tools" "${SH_PKGS[@]}"
    if [[ $PM == dnf || $PM == apt ]] && ! have starship; then
      warn "starship is not in the $PM repos. Install it with: curl -sS https://starship.rs/install.sh | sh"
    fi
  else warn "unknown package manager, install zsh + plugins and starship yourself"; fi
elif ! have zsh && [[ $APP == 1 ]]; then
  echo "  ${dim}tip: ./setup.sh --shell also installs zsh, starship and the CLI tools used by the presets${off}"
fi

# ---------------------------------------------------------------- rounded corners effect
confirm() { [[ $YES == 1 ]] && return 0; read -r -p "  $1 [Y/n] " r; [[ ${r:-y} =~ ^[Yy] ]]; }
corners_installed() { ls /usr/lib{,64}/qt6/plugins/kwin/effects/plugins/kwin4_effect_shapecorners.so >/dev/null 2>&1; }
if [[ $CORNERS == 1 ]]; then
  step "Rounded Corners effect"
  COPR=https://copr.fedorainfracloud.org/coprs/matinlotfali/KDE-Rounded-Corners/repo/fedora-$(rpm -E %fedora 2>/dev/null || echo 0)/matinlotfali-KDE-Rounded-Corners-fedora-$(rpm -E %fedora 2>/dev/null || echo 0).repo
  if corners_installed; then ok "already installed"
  else case $PM in
    pacman)
      if pacman -Si kwin-effect-rounded-corners >/dev/null 2>&1; then "${INSTALL[@]}" kwin-effect-rounded-corners
      elif have paru; then paru -S kwin-effect-rounded-corners-git
      elif have yay; then yay -S kwin-effect-rounded-corners-git
      else warn "not in your repos; install kwin-effect-rounded-corners-git from the AUR"; fi ;;
    dnf)
      confirm "Enable the matinlotfali/KDE-Rounded-Corners COPR and install it?" &&
        sudo dnf copr enable -y matinlotfali/KDE-Rounded-Corners && sudo dnf install -y kwin-effect-roundcorners ;;
    ostree)
      echo "  This layers kwin-effect-roundcorners from a COPR with rpm-ostree (reboot needed)."
      echo "  ${dim}It is built per KWin version: if an update ships a newer KWin first, the update waits for it.${off}"
      if confirm "Continue?"; then
        sudo curl -fsSLo /etc/yum.repos.d/kde-rounded-corners.repo "$COPR"
        sudo rpm-ostree install kwin-effect-roundcorners && warn "reboot to finish"
      fi ;;
    *) warn "install it from https://github.com/matinlotfali/KDE-Rounded-Corners" ;;
  esac; fi
fi

# ---------------------------------------------------------------- check the result
if [[ $APP == 1 ]]; then
  step "Checking"
  # Use a Python that has the GTK bindings: the system one, not Homebrew's/pyenv's/conda's
  PY=""
  for c in /usr/bin/python3 $(type -ap python3); do
    "$c" -c "import gi" 2>/dev/null && { PY=$c; break; }
  done
  [[ -n $PY ]] || die "no Python with GTK bindings found (PyGObject). Install python-gobject / python3-gobject"
  ok "Python: $PY"
  "$PY" - <<'PY' || die "Python GTK4/libadwaita bindings are missing (see above)"
import gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk
import cairo
v = (Adw.get_major_version(), Adw.get_minor_version())
if v < (1, 7):
    raise SystemExit(f"libadwaita {v[0]}.{v[1]} is too old, 1.7 or newer is needed")
print(f"  \033[32mok\033[0m GTK {Gtk.get_major_version()}.{Gtk.get_minor_version()}, libadwaita {v[0]}.{v[1]}")
PY
  for t in kreadconfig6 kwriteconfig6 plasma-apply-colorscheme; do
    have $t && ok "$t" || warn "$t missing (part of KDE Plasma 6), applying looks will not work without it"
  done
  if have qdbus-qt6 || have qdbus6 || [[ -x /usr/lib/qt6/bin/qdbus ]]; then ok "qdbus"; else warn "qdbus (Qt 6) not found"; fi
  fc-list : family 2>/dev/null | grep -i 'Symbols Nerd Font' >/dev/null && ok "Nerd Font symbols" || warn "Symbols Nerd Font not found, prompt icons will show as boxes"
  "$PY" -c "import PIL" 2>/dev/null && ok "Pillow (text and picture logos)" || warn "Pillow missing: text/picture logos for fastfetch won't work"
  have ffmpeg && ok "ffmpeg (video conversion)" || warn "ffmpeg missing: videos can't be converted to ASCII (pictures and GIFs still can)"
  ls /usr/lib{,64}/qt6/qml/QtWebEngine >/dev/null 2>&1 && ok "Qt WebEngine (live wallpapers)" || warn "Qt WebEngine (QML) not found: live ASCII wallpapers need it"

  step "Installing Rice Studio"
  "$SRC/studio/install.sh"
fi

echo
echo "${bold}Done.${off} Open ${bold}Rice Studio${off} from the app menu, or run: ${bold}rice-studio${off}"
[[ :$PATH: == *":$HOME/.local/bin:"* ]] || echo "${dim}(~/.local/bin is not in your PATH yet; log out and back in, or use the app menu)${off}"

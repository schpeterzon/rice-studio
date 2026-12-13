# ~/.zshrc - rice edition. Works on Arch/CachyOS (pacman), Fedora, Debian/Ubuntu and Bazzite (Homebrew).
# Plugins: zsh-autosuggestions zsh-syntax-highlighting zsh-history-substring-search (./setup.sh --shell installs them)
BREW=/home/linuxbrew/.linuxbrew
[[ -x $BREW/bin/brew ]] && eval "$($BREW/bin/brew shellenv)"
for e in nvim vim nano; do command -v $e >/dev/null && { export EDITOR=$e VISUAL=$e; break; }; done
export PAGER=less
command -v bat >/dev/null && export MANPAGER="sh -c 'col -bx | bat -l man -p'"
for d in $HOME/.local/bin $HOME/.cargo/bin; do [[ -d $d ]] && path=($d $path); done

# Find a plugin wherever the package manager put it (pacman, dnf, apt, Homebrew)
plugin() {
  local d
  for d in /usr/share/zsh/plugins/$1 /usr/share/$1 /usr/share/zsh/site-functions/$1 $BREW/share/$1; do
    [[ -r $d/$1.zsh ]] && { source $d/$1.zsh; return 0; }
  done
  return 1
}

# History
HISTFILE=${RICE_HISTFILE:-$HOME/.zsh_history} HISTSIZE=50000 SAVEHIST=50000
setopt share_history hist_ignore_all_dups hist_reduce_blanks inc_append_history extended_history
setopt auto_cd auto_pushd pushd_ignore_dups interactive_comments no_beep glob_dots

# Completion
autoload -Uz compinit && compinit -C
zstyle ':completion:*' menu select
zstyle ':completion:*' matcher-list 'm:{a-z}={A-Z}' 'r:|=*' 'l:|=* r:|=*'
zstyle ':completion:*' list-colors "${(s.:.)LS_COLORS}"
zstyle ':completion:*:descriptions' format '%F{8}-- %d --%f'

# Keys
bindkey -e
bindkey '^[[1;5C' forward-word
bindkey '^[[1;5D' backward-word
bindkey '^H' backward-kill-word

# Plugins
plugin zsh-autosuggestions
plugin zsh-history-substring-search && { bindkey '^[[A' history-substring-search-up; bindkey '^[[B' history-substring-search-down; }
ZSH_AUTOSUGGEST_STRATEGY=(history completion)
ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE='fg=8'

# Tools
command -v starship >/dev/null && eval "$(starship init zsh)"
command -v zoxide >/dev/null && eval "$(zoxide init zsh --cmd cd)"
command -v atuin >/dev/null && eval "$(atuin init zsh --disable-up-arrow)"
command -v fzf >/dev/null && source <(fzf --zsh)
export FZF_DEFAULT_OPTS="--height 40% --layout reverse --border rounded --info inline-right"

# Aliases
command -v eza >/dev/null && alias ls='eza --icons=auto --group-directories-first'
command -v eza >/dev/null && alias ll='eza -lh --icons=auto --git --group-directories-first'
command -v eza >/dev/null && alias la='eza -lah --icons=auto --git'
command -v eza >/dev/null && alias tree='eza --tree --level 2 --icons=auto'
command -v bat >/dev/null && alias cat='bat --paging=never --style=plain'
alias g='git' gs='git status -sb' gl='git log --oneline --graph -15'
alias icat='kitten icat' ssh='kitten ssh'
alias day='rice-theme day' night='rice-theme night' moss='rice-theme neutral-moss' slate='rice-theme neutral-slate'
if   command -v ujust  >/dev/null; then alias up='ujust update'
elif command -v paru   >/dev/null; then alias up='paru -Syu'
elif command -v yay    >/dev/null; then alias up='yay -Syu'
elif command -v pacman >/dev/null; then alias up='sudo pacman -Syu'
elif command -v dnf    >/dev/null; then alias up='sudo dnf upgrade'
elif command -v apt    >/dev/null; then alias up='sudo apt update && sudo apt upgrade'; fi

# Syntax highlighting must load last
plugin zsh-syntax-highlighting

# Bazzite aliases fastfetch to its own config; when you have one of your own (Rice Studio > Fetch), use yours
[[ -f ${XDG_CONFIG_HOME:-$HOME/.config}/fastfetch/config.jsonc ]] && unalias fastfetch 2>/dev/null

# system info on login shells: rice-fetch (Rice Studio → Fetch, animated logo) if set up, else fastfetch
if [[ -o login && $SHLVL -le 2 ]]; then
  if command -v rice-fetch >/dev/null && [[ -f ${XDG_DATA_HOME:-$HOME/.local/share}/rice-studio/fetch/anim.json ]]; then rice-fetch
  else fastfetch --logo-type small 2>/dev/null; fi
fi

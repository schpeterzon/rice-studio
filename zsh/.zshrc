# ~/.zshrc - rice edition. Needs: brew install zsh zsh-autosuggestions zsh-syntax-highlighting zsh-history-substring-search
BREW=/home/linuxbrew/.linuxbrew
[[ -x $BREW/bin/brew ]] && eval "$($BREW/bin/brew shellenv)"
export EDITOR=nvim VISUAL=nvim PAGER=less MANPAGER="sh -c 'col -bx | bat -l man -p'"
export PATH="$HOME/.local/bin:$HOME/.rokit/bin:$HOME/.opencode/bin:$PATH"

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

# Plugins (brew)
for f in zsh-autosuggestions/zsh-autosuggestions.zsh zsh-history-substring-search/zsh-history-substring-search.zsh; do
  [[ -r $BREW/share/$f ]] && source $BREW/share/$f
done
bindkey '^[[A' history-substring-search-up
bindkey '^[[B' history-substring-search-down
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
alias up='ujust update'

# Syntax highlighting must load last
[[ -r $BREW/share/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh ]] && source $BREW/share/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh

[[ -o login && $SHLVL -le 2 ]] && fastfetch --logo-type small 2>/dev/null

# Fish configuration (Ryoku-inspired setup)

set -g fish_greeting
fish_add_path -g ~/.local/bin

if status is-interactive
    # Apply pywal16 terminal color sequences from current wallpaper
    if test -f ~/.cache/wal/sequences
        cat ~/.cache/wal/sequences
    end

    # Show clean system summary on terminal open
    if command -q fastfetch
        fastfetch
    end

    # Starship prompt (or clean built-in fallback if starship is not installed)
    if command -q starship
        starship init fish | source
    else
        function fish_prompt
            set -l last_status $status
            set_color brblue
            echo -n (prompt_pwd)
            set_color normal
            if test $last_status -eq 0
                set_color brcyan
            else
                set_color brred
            end
            echo -n " ❯ "
            set_color normal
        end
    end

    # Useful aliases
    if command -q eza
        alias ls "eza --icons --group-directories-first"
        alias ll "eza -la --icons --group-directories-first"
        alias lt "eza --tree --level=2 --icons"
    else
        alias ll "ls -lah --color=auto"
    end

    if command -q bat
        alias cat "bat --style=plain"
    end

    alias c "clear"
    alias .. "cd .."
    alias ... "cd ../.."
    alias ff "fastfetch"
end

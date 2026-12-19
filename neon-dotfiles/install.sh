#!/usr/bin/env bash
# Links this repo into place. Existing files are moved aside (*.bak-DATE), never deleted.
# Safe to run again. Your i3 config is not edited: the two lines to add are printed at the end.
set -euo pipefail
REPO="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
I3="${XDG_CONFIG_HOME:-$HOME/.config}/i3"
DATA="$HOME/.local/share/neon"

link() {  # link SOURCE TARGET
    if [ "$(readlink -f "$2" 2>/dev/null)" = "$1" ]; then echo "ok      $2"; return; fi
    if [ -e "$2" ] || [ -L "$2" ]; then mv "$2" "$2.bak-$(date +%F-%H%M%S)"; echo "backup  $2"; fi
    mkdir -p "$(dirname "$2")"; ln -s "$1" "$2"; echo "link    $2"
}

echo "== dependencies"
missing=()
for c in i3 i3-msg eww picom mpv feh dunst rofi kvantummanager qt6ct python3 ffmpeg gresource fc-match xrandr pactl powerprofilesctl brightnessctl xsecurelock; do
    command -v "$c" >/dev/null || missing+=("$c")
done
for m in gi cairo i3ipc Xlib numpy PIL; do python3 -c "import $m" 2>/dev/null || missing+=("python:$m"); done
for f in "JetBrainsMono Nerd Font" "Noto Sans CJK JP" "Noto Serif CJK JP"; do
    [ -n "$(fc-list "$f" 2>/dev/null)" ] || missing+=("font:$f")
done
if [ ${#missing[@]} -gt 0 ]; then printf 'missing %s\n' "${missing[@]}"; else echo "all there"; fi

echo "== links"
link "$REPO/neon" "$I3/neon"
link "$REPO/bin/rofi" "$HOME/.local/bin/rofi"
mkdir -p "$I3/themes" "$DATA"
if [ ! -e "$I3/themes/classic.conf" ]; then
    echo "# your own setup: move the bar { } block, wallpaper and client.* colours of your i3 config here" >"$I3/themes/classic.conf"
fi
if [ ! -e "$I3/theme.conf" ] && [ ! -L "$I3/theme.conf" ]; then
    ln -s themes/classic.conf "$I3/theme.conf"; echo classic >"$DATA/theme"
fi

if [ "${1:-}" != "--no-render" ]; then
    echo "== wallpapers (rendered for your screen, takes a few minutes each, only once)"
    for p in "$REPO"/neon/palettes/*.json; do
        t="$(basename "$p" .json)"
        if [ -f "$DATA/wall/$t.mp4" ]; then echo "ok      $t"; else python3 "$REPO/neon/wall/render.py" "$t"; fi
    done
fi

if ! grep -q 'include ~/.config/i3/theme.conf' "$I3/config" 2>/dev/null; then cat <<'MSG'

Almost done. Move your bar { } block, wallpaper and client.* colours from ~/.config/i3/config
to ~/.config/i3/themes/classic.conf, then add this to the end of ~/.config/i3/config:

    bindsym $mod+Shift+t exec --no-startup-id ~/.config/i3/neon/theme menu
    include ~/.config/i3/theme.conf
MSG
fi

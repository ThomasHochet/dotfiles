#!/usr/bin/env bash
# eww deflisten: default sink volume/mute as JSON
export LC_ALL=C
state() {
    v=$(pactl get-sink-volume @DEFAULT_SINK@ | grep -oE '[0-9]+%' | head -1 | tr -d %)
    m=$(pactl get-sink-mute @DEFAULT_SINK@ | grep -q yes && echo true || echo false)
    echo "{\"vol\": ${v:-0}, \"muted\": $m}"
}
state
pactl subscribe 2>/dev/null | grep --line-buffered -E "sink|server" | while read -r _; do state; done

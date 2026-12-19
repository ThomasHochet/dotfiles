#!/usr/bin/env bash
# eww deflisten: traffic of the interface with the default route
human() { if [ "$1" -ge 1048576 ]; then printf '%d.%d MB/s' $(($1 / 1048576)) $(($1 % 1048576 * 10 / 1048576)); else printf '%d kB/s' $(($1 / 1024)); fi; }
while :; do
    i=$(awk '$2 == "00000000" {print $1; exit}' /proc/net/route); d=/sys/class/net/$i/statistics
    if [ -n "$i" ]; then
        read -r r < "$d/rx_bytes"; read -r t < "$d/tx_bytes"
        [ "$i" = "$o" ] && echo "{\"down\":\"$(human $(((r - R) / 2)))\",\"up\":\"$(human $(((t - T) / 2)))\"}"
        R=$r; T=$t
    else echo '{"down":"圏外","up":"圏外"}'; fi
    o=$i; sleep 2
done

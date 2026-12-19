#!/usr/bin/env bash
# eww defpoll: clock with Japanese + English dates
days=(日 月 火 水 木 金 土)
read -r hm mo d w en < <(LC_ALL=C date '+%H:%M %-m %-d %w %a_%d_%b')
echo "{\"hm\":\"$hm\",\"jp\":\"${mo}月${d}日(${days[$w]})\",\"en\":\"$(echo "${en//_/ }" | tr a-z A-Z)\"}"

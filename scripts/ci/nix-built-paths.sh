#!/usr/bin/env bash
set -euo pipefail

action="$1"
directory="$2"

case "$action" in
  save)
    mkdir -p "$directory"
    nix path-info --recursive --sigs "${@:3}" | awk '!/ [^ ]+-1:/ { print $1 }' > "$directory/paths"
    mapfile -t paths < "$directory/paths"
    ((${#paths[@]} > 0))
    nix-store --query --references "${paths[@]}" | sort -u | grep -vxFf "$directory/paths" > "$directory/references"
    nix-store --export "${paths[@]}" | zstd -T0 -q -f -o "$directory/built.zst"
    echo "Saved ${#paths[@]} built packages, $(du -h "$directory/built.zst" | cut -f1)"
    ;;
  restore)
    if [[ ! -f "$directory/built.zst" ]]; then
      echo "No built packages to restore"
      exit 0
    fi
    xargs nix-store --realise < "$directory/references" > /dev/null
    zstd -dc "$directory/built.zst" | nix-store --import > /dev/null
    echo "Restored $(wc -l < "$directory/paths") built packages"
    ;;
  *)
    echo "usage: $0 save|restore DIRECTORY [INSTALLABLE...]" >&2
    exit 2
    ;;
esac

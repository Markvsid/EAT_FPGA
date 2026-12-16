#!/bin/bash
set -euo pipefail

if (( EUID != 0 )); then
    echo "Run as root on the KV260: sudo bash $0" >&2
    exit 1
fi

cd -- "$(dirname -- "$0")"
apps=$(xmutil listapps)
eat_slot=$(awk '$1 == "eat-kv260" {print $NF}' <<< "$apps")
starter_slot=$(awk '$1 == "k26-starter-kits" {print $NF}' <<< "$apps")
if [[ -z "$eat_slot" ]]; then
    echo "The eat-kv260 firmware package is missing." >&2
    exit 1
fi
if [[ "$eat_slot" == "-1" ]]; then
    if [[ "$starter_slot" == "0," ]]; then
        xmutil unloadapp
    fi
    xmutil loadapp eat-kv260
fi
if [[ ! -c /dev/eat_dma_buffer ]]; then
    insmod ./eat_dma_buffer.ko
fi
exec python3 -u ./kv260_smoke_coherent.py

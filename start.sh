#!/bin/sh
set -eu

BOT_LOG=/tmp/bot.log
ARIA2_LOG=/tmp/aria2.log

aria2c --conf-path=./config/aria2.conf \
    --enable-color=false \
    --log="$ARIA2_LOG" \
    --log-level=info >> "$ARIA2_LOG" 2>&1 &
ARIA2_PID=$!

# Wait briefly for Aria2 RPC port to listen
for i in $(seq 1 15); do
    if wget -qO /dev/null --post-data='{"jsonrpc":"2.0","id":"1","method":"aria2.getVersion"}' http://127.0.0.1:${ARIA2_RPC_PORT:-6800}/jsonrpc 2>/dev/null; then
        break
    fi
    sleep 1
done

trap 'kill "$ARIA2_PID" 2>/dev/null || true' EXIT

python3.10 -u ./bot.py 2>&1 | tee -a "$BOT_LOG"

#!/usr/bin/env bash
# Launch Santa's Magic Mirror on the RDK X5 touchscreen.
cd "$(dirname "$0")"
export DISPLAY=${DISPLAY:-:0}
export XAUTHORITY=${XAUTHORITY:-$HOME/.Xauthority}
export PATH="$HOME/.local/bin:$PATH"
exec python3 -m santa.main "$@" 2> >(grep -v --line-buffered onnxruntime >&2)

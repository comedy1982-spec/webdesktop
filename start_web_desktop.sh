#!/bin/sh
# macOS / Linux: 이 폴더를 http://localhost:8000 으로 띄움
cd "$(dirname "$0")"
( sleep 2; (open http://localhost:8000/ 2>/dev/null || xdg-open http://localhost:8000/) >/dev/null 2>&1 ) &
python3 -m http.server 8000 --bind 127.0.0.1

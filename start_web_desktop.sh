#!/bin/sh
# macOS / Linux: 웹 데스크톱을 http://localhost:8000 으로 띄움 (ECU ALM 은 바탕화면에서 켜짐)
cd "$(dirname "$0")"
exec python3 launcher.py "$@"

#!/bin/sh
# macOS / Linux: 웹 데스크톱을 http://localhost:8000 으로 띄움 (ECU ALM 은 바탕화면에서 켜짐)
#   ./start_web_desktop.sh      (macOS 는 start_web_desktop.command 를 더블클릭해도 됨)
# Python 3.9 이상을 찾아 launcher.py 를 실행합니다. ECU ALM 의 가상환경·라이브러리와 화면용 라이브러리는
# 런처가 처음 한 번 알아서 설치합니다. 다른 위치의 Python 은  export ECUALM_PYTHON=/경로/python3
cd "$(dirname "$0")" || exit 1

PY=""
OLDVER=""
for c in ${ECUALM_PYTHON:+"$ECUALM_PYTHON"} python3.14 python3.13 python3.12 python3.11 python3.10 python3.9 python3 python \
         /opt/homebrew/bin/python3 /usr/local/bin/python3 "$HOME/.pyenv/shims/python3"; do
    command -v "$c" >/dev/null 2>&1 || [ -x "$c" ] || continue
    if "$c" -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 3)" >/dev/null 2>&1; then PY="$c"; break; fi
    [ -z "$OLDVER" ] && OLDVER="$("$c" -c "import sys; print(sys.version.split()[0])" 2>/dev/null)"
done

if [ -z "$PY" ]; then
    if [ -n "$OLDVER" ]; then echo "❌  Python $OLDVER 이 있지만 3.9 이상이 필요합니다."; else echo "❌  Python 3.9 이상을 찾지 못했습니다."; fi
    echo ""
    echo "   설치 방법 (하나만):"
    if [ "$(uname)" = "Darwin" ]; then
        echo "   brew install python@3.12      또는  https://www.python.org/downloads/macos/"
    else
        echo "   Ubuntu/Debian:  sudo apt install python3 python3-venv"
        echo "   Fedora:         sudo dnf install python3"
    fi
    echo "   다른 위치에 설치돼 있으면:  export ECUALM_PYTHON=/경로/python3  후 다시 실행"
    echo ""
    echo "   지금은 런처 없이 index.html 을 엽니다 (계산기·메모장·엑셀·게임은 되고, ECU ALM 자동 실행은 안 됨)."
    if command -v open >/dev/null 2>&1 && [ "$(uname)" = "Darwin" ]; then open index.html
    elif command -v xdg-open >/dev/null 2>&1; then xdg-open index.html >/dev/null 2>&1 &
    fi
    exit 1
fi

echo "Python: $("$PY" --version 2>&1) ($PY)"
exec "$PY" launcher.py "$@"

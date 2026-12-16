#!/bin/sh
# macOS: Finder 에서 더블클릭하면 웹 데스크톱을 띄웁니다 (start_web_desktop.sh 와 같음)
cd "$(dirname "$0")" || exit 1
sh ./start_web_desktop.sh "$@"
status=$?
[ $status -ne 0 ] && { printf "엔터를 누르면 창이 닫힙니다..."; read _; }
exit $status

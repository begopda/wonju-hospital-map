#!/bin/bash
# 원주 의료기관 지도 로컬 실행 (macOS) – 더블클릭하면 이 폴더를 http://127.0.0.1:8000 으로 엽니다.
# 처음 실행 시 "확인되지 않은 개발자" 경고가 나오면 Finder에서 우클릭 → 열기.
cd "$(dirname "$0")" || exit 1
PORT=8000
echo "원주 의료기관 지도: http://127.0.0.1:$PORT  (끝내려면 이 창을 닫거나 Ctrl+C)"
( sleep 1; open "http://127.0.0.1:$PORT/" ) &
exec python3 -m http.server "$PORT" --bind 127.0.0.1

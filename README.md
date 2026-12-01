# Web Desktop

[ECU ALM](https://github.com/comedy1982-spec/Alm)과 보조 앱(계산기·메모장·엑셀·브라우저·터미널·게임)을 브라우저 하나에서 창으로 띄워 쓰는 웹 데스크톱입니다. HTML 파일 하나로 되어 있고 설치할 것은 없습니다.

## 실행

1. 이 저장소와 [ECU ALM](https://github.com/comedy1982-spec/Alm) 저장소를 **같은 상위 폴더**에 받습니다.
   ```
   work/
     Alm/          ← ECU ALM
     webdesktop/   ← 이 저장소
   ```
2. `start_web_desktop.bat`(Windows) 또는 `./start_web_desktop.sh`(macOS·Linux)를 실행합니다. 크롬에서 http://localhost:8000 이 열립니다.
3. 바탕화면의 **ECU ALM** 아이콘을 누르면 ALM 서버가 자동으로 켜지고 창 안에 열립니다. `run_windows.bat`을 따로 실행할 필요가 없습니다.
   - 처음 한 번은 ALM 폴더에 가상환경(.venv)을 만들고 패키지를 설치하느라 몇 분 걸릴 수 있습니다. 진행 로그가 창에 표시됩니다.
   - ALM 폴더를 찾지 못하면 창에 경로 입력칸이 나옵니다. 경로를 입력하면 `launcher.json`에 저장됩니다.
     `--alm-dir` 옵션이나 `ECUALM_DIR` 환경 변수로 지정할 수도 있습니다.
4. 실행 창(검은 창)을 닫으면 웹 데스크톱과, 거기서 켠 ECU ALM이 함께 종료됩니다.

필요한 것: Python 3.9 이상
- `start_web_desktop.bat`은 `py` 런처, PATH의 `python`/`python3`, 일반 설치 폴더(`%LOCALAPPDATA%\Programs\Python\Python3*` 등) 순서로 Python을 찾습니다.
- 찾지 못하면 winget으로 Python 3.12를 현재 사용자 계정에 설치할지 묻습니다(관리자 권한 불필요).
- 설치하지 않으면 런처 없이 `index.html`을 바로 엽니다. 계산기·메모장·엑셀·게임은 그대로 쓸 수 있고, ECU ALM 자동 실행만 안 됩니다.

### 런처(launcher.py)가 하는 일

브라우저는 보안상 PC 프로그램을 실행할 수 없어서, `launcher.py`가 그 역할을 맡습니다.

- `index.html`을 http://localhost:8000 으로 제공합니다(127.0.0.1에서만 접속 가능).
- `/api/alm/start`, `/api/alm/stop`, `/api/alm/status`로 ECU ALM 서버(`python -m ecualm serve`, 포트 8765)를 켜고 끕니다.
- 켜기·끄기 요청은 같은 출처에서 `X-Web-Desktop` 헤더를 붙인 요청만 받습니다. 다른 웹사이트가 이 기능을 호출할 수 없습니다.
- 표준 라이브러리만 사용합니다.

> `index.html`을 더블클릭해서 바로(file://) 열면 ALM 자동 실행이 되지 않고, ALM 로그인 쿠키(`SameSite=Strict`)도 창 안에서 유지되지 않습니다. 항상 시작 스크립트로 여세요.

## 앱

| 앱 | 내용 |
|---|---|
| ECU ALM | 아이콘을 누르면 ECU ALM 서버를 자동으로 켜고 창 안에 띄웁니다. 웹 데스크톱을 localhost가 아닌 곳에서 열면 주소 입력과 새 탭 열기 런처로 바뀝니다. 폰처럼 다른 기기에서 열 때는 PC의 IP 주소를 입력하고, ALM을 `ecualm serve --host 0.0.0.0`으로 실행합니다. |
| 엑셀 | 수식(사칙연산, 비교, `&`, 셀·범위 참조)과 SUM·AVERAGE·MIN·MAX·COUNT·COUNTA·PRODUCT·IF·AND·OR·NOT·ROUND·ABS·SQRT·CONCAT·LEN·UPPER·LOWER를 지원합니다. .xlsx/.xls/.csv를 열고 .xlsx로 저장합니다(SheetJS를 cdnjs에서 필요할 때 불러옴). 엑셀과 복사·붙여넣기로 주고받을 수 있습니다. |
| 브라우저 | 주소창이 있는 iframe 브라우저입니다. 로컬 서버는 창 안에 열리고, 다른 페이지 안에 뜨는 걸 막아 둔 사이트(구글, 네이버 등)는 `↗ 새 탭`으로 엽니다. |
| 메모장 | 여러 메모를 브라우저(localStorage)에 자동 저장합니다. |
| 계산기 | 키보드 입력을 지원합니다. |
| 별빛 방어대 | 오리지널 편대 슈팅 게임입니다. ← → 로 이동하고 Space로 발사하며, 터치로는 끌어서 이동합니다. 최고 점수가 저장됩니다. |
| 반짝 퍼즐 | 오리지널 3매치 퍼즐입니다. 보석을 끌거나 두 번 탭해서 바꿉니다. 4개를 맞추면 줄 보석, L·T 모양은 폭탄, 5개는 프리즘이 생깁니다. 이동 횟수 안에 목표 점수를 넘기면 다음 레벨로 갑니다. |
| 별똥별 핀볼 | 오리지널 테이블 핀볼입니다. Z/← 와 M/→ 로 플리퍼를 움직이고, Space를 꾹 눌렀다 떼서 발사합니다(오래 누를수록 세게). 터치로는 화면 왼쪽·오른쪽을 누릅니다. 위쪽 레인 3개를 모두 켜면 점수 배수가 올라갑니다(최대 x5). |
| 터미널 | `help`, `ls`, `open <앱>`, `web <주소>`, `calc <수식>`, `memo <내용>`, `notes`, `alm start\|stop\|status`, `ps`, `kill <pid>`, `focus <pid>` |

## 앱 추가하기

`index.html`의 `APPS` 목록에 항목을 하나 추가하면 바탕화면 아이콘, 시작 메뉴, 터미널 `open` 명령에 자동으로 들어갑니다.

```js
myapp: { name: "내 앱", glyph: "A", color: "#2563eb", w: 600, h: 400, mount: (root, opts) => { root.innerHTML = "..."; } },
```

`mount`가 함수를 반환하면 창을 닫을 때 그 함수가 호출됩니다(정리용).

## 데이터

메모, 엑셀 시트, ALM 주소는 이 브라우저의 localStorage에만 저장됩니다. 다른 브라우저나 기기와는 공유되지 않습니다.

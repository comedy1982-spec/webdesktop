# Web Desktop

[ECU ALM](https://github.com/comedy1982-spec/Alm)과 보조 앱(계산기·메모장·엑셀·브라우저·터미널)을 브라우저 하나에서 창으로 띄워 쓰는 웹 데스크톱입니다. HTML 파일 하나로 되어 있고 설치할 것은 없습니다.

## 실행

1. 이 저장소와 [ECU ALM](https://github.com/comedy1982-spec/Alm) 저장소를 **같은 상위 폴더**에 받습니다. AllInOneDesign도 쓰려면 [pcb-viewer](https://github.com/comedy1982-spec/pcb-viewer) 저장소를, AllInOneCode도 쓰려면 allinonecode 저장소를 같은 곳에 받습니다.
   ```
   work/
     Alm/          ← ECU ALM
     pcb-viewer/   ← AllInOneDesign (선택)
     allinonecode/ ← AllInOneCode (선택)
     git-studio/   ← GitStudio (선택)
     misrac-rule-checker/ ← MISRA C 검사 (선택)
     sw_ut_it/     ← UT/IT Studio (선택)
     webdesktop/   ← 이 저장소
   ```
2. 시작 스크립트를 실행합니다. 크롬에서 http://localhost:8000 이 열립니다.
   - Windows: `start_web_desktop.bat`
   - macOS: `start_web_desktop.command`(Finder에서 더블클릭) 또는 `./start_web_desktop.sh`
   - Linux: `./start_web_desktop.sh`
3. 첫 화면의 **ECU ALM** 바로가기를 누르면 ALM 서버가 자동으로 켜지고 창 안에 열립니다. `run_windows.bat`을 따로 실행할 필요가 없습니다.
   - 처음 한 번은 ALM 폴더에 가상환경(.venv)을 만들고 필요한 라이브러리(python-docx, PyMuPDF, pdfplumber, openpyxl, Pillow)를 설치하느라 몇 분 걸릴 수 있습니다. 진행 로그가 창에 표시됩니다.
   - 켤 때마다 라이브러리가 다 있는지 확인하고, 빠졌거나 ALM의 `requirements.txt`가 바뀌었으면 다시 설치합니다. `.venv`가 망가졌으면(Python을 옮기거나 업데이트한 경우) 새로 만듭니다.
   - 회사망에서 설치가 막히면 한 번 더 시도합니다: Windows는 PC가 믿는 인증서를 pip에 넣고, 프록시를 OS에 설정해 두었으면 그 프록시로. 그래도 안 되면 ALM 폴더의 `run_windows.bat`이나 오프라인 묶음(`ecualm-wheels-win64.zip`)을 쓰라고 안내합니다.
   - ALM 폴더를 찾지 못하면 창에 경로 입력칸이 나옵니다. 경로를 입력하면 `launcher.json`에 저장됩니다.
     `--alm-dir` 옵션이나 `ECUALM_DIR` 환경 변수로 지정할 수도 있습니다.
4. 실행 창(검은 창)을 닫으면 웹 데스크톱과, 거기서 켠 ECU ALM이 함께 종료됩니다.

필요한 것: Python 3.9 이상 (나머지는 처음 실행할 때 자동으로 받습니다)
- `start_web_desktop.bat`은 `ECUALM_PYTHON` 환경 변수, `py` 런처, PATH의 `python`/`python3`, 일반 설치 폴더(`%LOCALAPPDATA%\Programs\Python\Python3*`, Program Files, Anaconda · Miniconda), Microsoft Store의 `python3.*.exe` 순서로 Python을 찾습니다. 다른 곳에 설치했으면 `setx ECUALM_PYTHON "C:\...\python.exe"`로 한 번 알려 주면 됩니다.
- 찾지 못하면 winget으로 Python 3.12를 현재 사용자 계정에 설치할지 묻습니다(관리자 권한 불필요). winget 원본을 `--source winget`으로 정해 두어, HTTPS를 검사하는 회사망에서 Microsoft Store 원본이 인증서 오류(0x8a15005e)로 실패해도 설치가 진행됩니다. 설치가 실패하면 그렇게 알리고 직접 설치하는 방법을 보여 줍니다.
- 설치하지 않으면 런처 없이 `index.html`을 바로 엽니다. 계산기·메모장·엑셀은 그대로 쓸 수 있고, ECU ALM 자동 실행만 안 됩니다.
- `start_web_desktop.sh`는 `ECUALM_PYTHON`, `python3.14`…`python3.9`, `python3`, `python`, Homebrew·pyenv 폴더 순서로 찾습니다. 없거나 너무 오래되면 설치 방법(macOS `brew install python@3.12`, Ubuntu `sudo apt install python3 python3-venv`, Fedora `sudo dnf install python3`)을 알려 주고 `index.html`을 바로 엽니다.

### 화면 라이브러리 (vendor/)

AllInOneDesign과 엑셀 앱이 쓰는 three.js · JSZip · SheetJS · pdf.js를 런처가 처음 켤 때 한 번 `vendor/` 폴더에 받아 둡니다. 그 뒤로는 인터넷이 없거나 cdnjs가 막힌 회사망에서도 화면이 동작합니다.

- npm 저장소(registry.npmjs.org)에서 받고, 파일마다 정해 둔 sha256이 맞을 때만 둡니다. 사내 npm 미러가 있으면 `NPM_CONFIG_REGISTRY` 환경 변수나 `~/.npmrc`의 `registry=`를 따릅니다. 직접 받지 못하면 PC에 npm이 있을 때 `npm pack`으로 한 번 더 시도합니다(npm의 프록시·인증서 설정 사용).
- 받지 못해도 멈추지 않습니다. 화면이 `vendor/` → cdnjs → jsdelivr 순서로 불러옵니다.
- 받지 않으려면 `launcher.py --no-vendor`로 실행합니다.

### 글꼴 (fonts/)

웹 데스크톱과 그 안의 모든 툴은 같은 글꼴을 씁니다: 화면은 **IBM Plex Sans KR**, 코드 · 로그처럼 폭이 고정된 글은 **IBM Plex Mono**. 파일이 `fonts/`에 들어 있어(1.9 MB, SIL Open Font License 1.1 · `fonts/LICENSE.txt`) 인터넷이 막힌 곳에서도 같습니다.

- 선언은 `shared/aio-fonts.css` 하나이고, 저장소마다 사본을 둡니다. 화면의 CSS에는 글꼴 이름 대신 `var(--aio-sans)` · `var(--aio-mono)`를 적습니다. 바꿀 때는 원본을 고친 뒤 사본에 그대로 복사합니다(`tests/test_fonts.py`가 비교).
- 런처가 여는 툴은 `/fonts/`에서 받습니다. 자기 서버로 여는 툴(SW DFMEA · TestAutoStudio · UT/IT Studio · GitStudio · MISRA C 검사)은 사본의 `/fonts/`를 `http://127.0.0.1:8000/fonts/`로 적고, ECU ALM과 회의는 다른 PC에서도 열기 때문에 파일을 따로 가지고 있습니다.
- 툴만 따로 켜서 런처가 없으면 jsDelivr에서, 그것도 안 되면 Segoe UI와 맑은 고딕으로 보입니다.
- 내보낸 보고서 · Word 문서와 첫 화면 로고의 글꼴은 그대로입니다.

### 모서리 (shared/aio-shape.css)

창 · 패널 · 탭 · 카드 · 단추 · 입력 칸의 둥근 정도는 모든 툴이 같은 일곱 크기를 씁니다: 4px(표 안의 표식) · 6px(작은 단추, 메뉴 줄, 서로 붙은 도킹 패널) · 8px(단추, 입력 칸, 탭) · 10px(패널 안의 카드, 메뉴) · 12px(창, 카드) · 16px(대화 상자) · 끝까지 둥근 것(개수 표시).

- 화면의 CSS에는 숫자 대신 `var(--aio-r-md)`처럼 이름을 적습니다. 바꿀 때는 `shared/aio-shape.css`를 고친 뒤 저장소마다 있는 사본에 그대로 복사합니다(`tests/test_shape.py`가 비교).
- 도킹 패널은 틈 없이 붙어 테두리 하나(1px)를 함께 쓰고, 그 선을 끌면 크기가 바뀝니다. 잡을 수 있는 폭은 8px입니다. 스크롤바의 손잡이는 4px로 가늘게 보이고 잡히는 폭은 그대로입니다.
- 최대화한 창과 화면 나누기로 붙인 창, 표의 칸, 코드 편집 칸은 네모 그대로입니다.

### 런처(launcher.py)가 하는 일

브라우저는 보안상 PC 프로그램을 실행할 수 없어서, `launcher.py`가 그 역할을 맡습니다.

- `index.html`을 http://localhost:8000 으로 제공합니다(127.0.0.1에서만 접속 가능).
- `/api/alm/start`, `/api/alm/stop`, `/api/alm/status`로 ECU ALM 서버(`python -m ecualm serve`, 포트 8765)를 켜고 끕니다.
- 켜기·끄기 요청은 같은 출처에서 `X-Web-Desktop` 헤더를 붙인 요청만 받습니다. 다른 웹사이트가 이 기능을 호출할 수 없습니다.
- AllInOneDesign의 빌드 결과(`dist/index.html`)를 `/aod/`로 제공합니다. Node.js는 필요 없습니다.
  폴더는 `--aod-dir` 옵션, `AOD_DIR` 환경 변수, `launcher.json`의 `aod_dir`, 이 폴더 옆의 `pcb-viewer`·`AllInOneDesign` 폴더 순서로 찾고, 못 찾으면 AllInOneDesign 창에서 경로를 입력합니다.
- AllInOne 페이지가 부르는 ECU-ALM 연결(`GET /alm/status`, `GET /alm/hwpkg`, `POST /alm/hwpkg/import`)을 런처가 ECU ALM으로 넘깁니다.
  토큰 없이 브라우저의 ECU ALM 로그인 쿠키(`ecualm_sid`, `ecualm_proj`)만 넘기므로, 웹 데스크톱에 로그인한 계정(아래 '로그인')의 권한으로 동작합니다.
  같은 주소(localhost:8000)에서 온 요청만 받고, 보내기(POST)는 AllInOne 페이지의 `X-AOD-ALM` 헤더와 JSON 본문이 있어야 합니다.
- AllInOneCode의 화면(`web/`)과 그 화면이 쓰는 `src/`·`samples/`만 `/aic/`로 제공합니다. 빌드가 없어 Node.js는 필요 없습니다.
  폴더는 `--aic-dir` 옵션, `AIC_DIR` 환경 변수, `launcher.json`의 `aic_dir`, 이 폴더 옆의 `allinonecode`·`AllInOneCode` 폴더 순서로 찾고, 못 찾으면 AllInOneCode 창에서 경로를 입력합니다.
- AllInOneCode가 부르는 `GET /aic/alm/swpkg`, `POST /aic/alm/swpkg/import`를 ECU ALM의 `/api/swpkg`, `/api/swpkg/import`로 넘깁니다. 보내기는 AllInOneCode의 `X-AIC-ALM` 헤더가 있어야 하고, AllInOneDesign의 헤더로는 보낼 수 없습니다.
  웹 데스크톱의 AllInOneCode에서는 AI 초안(`/aic/ai/*`)을 쓰지 않습니다. 회사 자료가 LLM으로 나가지 않게 막아 둔 것입니다.
- AllInOne의 AI 모드가 부르는 `/v1/backend`, `/v1/messages`를 아래 'AI 연결'의 Claude API 키로 대신 보냅니다(키는 페이지로 가지 않음). OpenAI 호환 서버로 설정한 경우에는 AllInOne AI를 쓸 수 없습니다.
- AI 비서의 LLM 호출(`/api/llm/chat`)을 대신 보냅니다. 답을 만들어지는 대로 넘기고(`stream: true`), Claude API 에는 프롬프트 캐시 표시를 붙여 같은 지침과 앞선 대화를 다시 읽지 않게 합니다. 스트림이나 캐시 표시를 모르는 서버에는 예전처럼 보냅니다(`docs/assistant.md` 의 "덜 기다리고 덜 쓰기").
- `/vendor/…`와 `/aod/vendor/…`로 위의 화면 라이브러리를 제공합니다(AllInOneDesign 폴더에 사본이 없을 때).
- AI 비서의 문제 · 개선 접수를 `assistant-reports.jsonl` 에 남깁니다(`/api/assistant/report*`). 접수할 때의 툴 상태 · 받은 버전 · 로그 끝부분을 런처가 붙이고, 모든 접수와 로그는 ECU ALM 의 관리자만 읽습니다.
- 표준 라이브러리만 사용합니다.

### 로그인 (한 번 로그인으로 모든 툴)

웹 데스크톱은 **ECU ALM 계정**으로 로그인합니다. 따로 만드는 계정은 없고, ECU ALM 의 사용자 · 역할(조회 · 엔지니어 · PM · 관리자) · 비밀번호를 그대로 씁니다.

- 열면 잠금 화면이 나옵니다. ECU ALM 이 꺼져 있으면 런처가 켜고, 켜지면 아이디 · 비밀번호를 받습니다. 아직 계정이 하나도 없으면 첫 관리자 계정을 만드는 화면이 나옵니다. 관리자가 만든 임시 비밀번호로 들어오면 먼저 새 비밀번호로 바꿉니다.
- 로그인하면 **ECU ALM 창, AllInOneDesign · AllInOneCode 의 ECU-ALM 연결, 찾기의 ECU ALM 항목, AI 비서**가 모두 그 계정으로 동작합니다. ECU ALM 창에서 다시 로그인할 필요가 없습니다.
  런처(`/api/auth/*`)가 ECU ALM 에 로그인을 넘기고, ECU ALM 이 준 로그인 쿠키(`ecualm_sid`, HttpOnly · SameSite=Strict)를 그대로 브라우저에 줍니다. 쿠키는 포트를 가리지 않아 localhost:8000 과 localhost:8765 가 같은 로그인을 씁니다.
- 작업 표시줄 오른쪽의 이름 단추에서 **비밀번호 바꾸기 · 로그아웃**을 합니다. 웹 데스크톱 · ECU ALM 창 어디서 로그아웃해도 ECU ALM 세션이 지워져 모든 툴이 함께 로그아웃되고, 다른 사람으로 로그인하면 열린 ECU ALM 창도 그 사람으로 바뀝니다.
- 로그인 유지 시간은 ECU ALM 설정(`alm.json` 의 `auth.session_hours`, `auth.idle_minutes`)을 따릅니다. 웹 데스크톱은 가끔 로그인이 살아 있는지 확인하지만, 이 확인은 사용으로 치지 않아 쓰지 않으면 세션이 끝납니다.
- AI 연결 설정 · AI 비서 · AllInOne AI(`/api/llm/*`, `/v1/messages`)와 ECU ALM 끄기는 로그인해야 씁니다.
- ECU ALM 을 찾지 못하거나 켜지 못하면 로그인할 수 없으니 **로그인 없이 쓰기**를 고를 수 있습니다(계산기 · 메모장 등만, ECU ALM 연결 없음). ECU ALM 에서 로그인을 끈 경우(`auth.enabled=false`)와 런처 없이 `index.html`을 바로 연 경우는 잠그지 않습니다.
- 정할 것은 없습니다. 공유 비밀 키나 따로 둘 설정 없이 ECU ALM 의 계정 데이터베이스(`Alm\.alm`)를 그대로 씁니다.

> `index.html`을 더블클릭해서 바로(file://) 열면 ALM 자동 실행이 되지 않고, ALM 로그인 쿠키(`SameSite=Strict`)도 창 안에서 유지되지 않습니다. 항상 시작 스크립트로 여세요.

## 가볍게 받기 · 업데이트 (git, get_suite.bat)

큰 설치 파일 대신 저장소에서 직접 받습니다. 처음에 약 25 MB, 그 뒤로는 바뀐 것만 받습니다.

1. 필요한 프로그램은 받으면서 설치합니다(없을 때만, winget): **Git**, **Python 3.12**(이 사용자만), **Node.js LTS**(회의 앱용, 관리자 확인 창이 뜰 수 있음). 그다음 ECU ALM 의 Python 라이브러리와 회의 앱의 npm 라이브러리를 받습니다. 묻고 나서 설치하려면 `set ECUALM_AUTO_INSTALL=0` 뒤에 실행하세요. 비공개 저장소라 처음 받을 때 GitHub 로그인 창이 뜹니다.
2. [`get_suite.bat`](https://raw.githubusercontent.com/comedy1982-spec/webdesktop/main/get_suite.bat) 하나를 받아 실행합니다. `C:\Users\<이름>\ECU-ALM-Suite` 에 네 프로그램을 받고 바로 실행합니다 (`get_suite.bat "D:\Work\Suite"` 처럼 폴더를 줄 수 있음).
3. 다음부터는 그 폴더의 **`Update.bat`** (최신으로 맞추고 실행) 또는 **`Start.bat`** (그냥 실행).

- 실행에 쓰는 파일만 받습니다: 테스트 · 예제 · 문서는 폴더에 두지 않습니다 (`suite_sync.py` 의 목록, 배포 묶음에서 빼는 것과 같음).
- **함께 주는 프로젝트**: Alm 저장소의 `projects/seed.txt` 에 적힌 프로젝트(한 줄에 이름 하나)는 그 PC 에 같은 이름의 프로젝트가 없을 때 한 번 `Alm\projects\` 에 꺼내 놓습니다. 이미 있으면 그대로 둡니다(그 뒤로는 그 PC 의 작업물). 다만 저장소의 그 프로젝트가 그 PC 가 받은 뒤로 바뀌었으면 `Update.bat` 이 알리고 **바꿀지 묻습니다**: `y` 이면 PC 의 것을 `Alm\projects_old\이름_날짜-시각` 으로 옮겨 두고(지우지 않음) 저장소의 것을 받습니다. PC 에서 직접 고친 내용은 새 것에 들어 있지 않으므로, 고친 적이 있으면 `N` 으로 두세요. 같은 판은 한 번만 묻고 그 뒤로는 한 줄로 알리기만 합니다. 묻지 않고 정하려면 `set ECUALM_PROJECT_UPDATE=1`(바꿈) 또는 `0`(그대로) 뒤에 실행합니다. ECU ALM 이 켜져 있으면 폴더를 옮길 수 없어 닫고 다시 실행하라고 알립니다. 되돌리려면 ECU ALM 을 닫고 `projects_old` 의 폴더를 `projects\이름` 자리에 다시 놓습니다.
- Python 은 받지 않습니다. PC 의 Python(3.9 이상)을 쓰고, 없으면 설치 파일이 넣는 `python\` 폴더를 씁니다: 설치 파일(Setup.exe)로 한 번 설치한 폴더에서 `get_suite.bat` 을 그 폴더로 실행하면(기본 폴더면 그냥 실행) git 으로 받는 폴더로 바뀝니다. 프로그램 파일만 새로 받고 프로젝트(`Alm\projects`) · 계정(`Alm\.alm`) · 설정 · `python\` 은 그대로입니다.
- 직접 고친 프로그램 파일이 원격에서도 바뀌었으면 그 저장소는 그대로 두고 `[!]` 로 알립니다 (나머지는 최신으로). 개발용으로 직접 clone 한 폴더(전체 이력)는 main 이고 고친 것이 없을 때만 `git pull` 합니다.
- macOS · Linux: `python3 webdesktop/suite_sync.py <폴더>` 가 같은 일을 합니다.

## 실행 파일 하나로 배포 (Windows, setup_exe/)

`ECU-ALM-Suite-Setup-<날짜>.exe` 하나를 받아 실행하면 `C:\Users\<이름>\ECU-ALM-Suite` 에 풀리고, 바탕 화면에 바로가기가 생기고, 바로 실행됩니다. Python 과 라이브러리가 들어 있어 PC 에 따로 설치할 것이 없고 인터넷 · 관리자 권한도 필요 없습니다.

```
pip install ziglang zstandard
python setup_exe/make_python_win.py --requirements ../Alm/requirements.txt --out build/python     # Windows 용 Python + 라이브러리
python make_package.py --python build/python --project DADU=... --out build                        # 묶음 zip (python/ 포함)
python setup_exe/make_setup_exe.py build/ECU-ALM-Suite-<날짜>.zip                                  # 실행 파일
```

- 어느 OS 에서나 만들 수 있습니다. Python 은 conda-forge 의 win-64 패키지(sha256 확인), 라이브러리는 PyPI 의 Windows 휠, 푸는 프로그램(`stub.c`)은 zlib 의 inflate · minizip 으로 만듭니다. 받은 것의 목록은 `python\PYTHON_SOURCES.txt` 에 남습니다.
- 묶음에 `python\` 가 있으면 시작 스크립트가 그 Python 으로 런처를 띄우고, 런처는 ECU ALM 도 그 Python 으로 바로 켭니다(`.venv` 를 만들지 않고 설치도 하지 않음). 직접 고른 Python(`ECUALM_PYTHON`)이 있으면 그것이 먼저입니다.
- 다시 실행하면(새 버전) 프로그램 파일만 바꿉니다. `Alm\projects\` 아래에 이미 있는 파일(프로젝트 DB)은 그대로 두고, 계정(`Alm\.alm`)과 설정(`webdesktop\launcher.json`)은 묶음에 없으므로 건드리지 않습니다. 실행 중이면 먼저 닫아야 합니다.
- `Setup.exe "D:\Work"` 는 `D:\Work\ECU-ALM-Suite` 에, `/Y` 는 묻지 않고, `/S` 는 묻지도 실행하지도 않고 풀기만 합니다. 레지스트리를 쓰지 않으므로 지울 때는 폴더와 바로가기만 삭제합니다.
- 서명되지 않은 실행 파일이라 처음 실행할 때 Windows 가 "PC 보호" 경고를 띄웁니다(추가 정보 → 실행). 사내에 돌릴 때는 코드 서명을 권합니다. 실행 파일은 zip 이기도 해서 7-Zip 으로 열어 직접 풀 수도 있습니다.

## DiagStudio

전 이름은 "진단 임계"입니다. 비서에게는 예전 이름으로 말해도 엽니다.

- **DiagStudio** (diaginfo 저장소): 회로의 부품 공차 · RC 필터 · FTTI 로 진단 항목마다 SW 임계값과 디바운스 횟수를 계산해 C 헤더로 저장합니다. AllInOneDesign 의 DiagStudio에서 저장한 프로젝트(JSON)를 엽니다.
- 화면 위의 **ECU ALM 입력 받기**는 ECU ALM 이 내려보내는 것을 읽습니다: 진단마다의 시간(그 진단의 요구사항이 구현하는 안전 목표의 FTTI 와 ECU 몫), DTC 표, 진단 요구사항. FTTI 가 다른 진단은 적용했을 때의 확정 횟수와 상태가 함께 나오고, 눌러야 바뀝니다. 런처는 `GET /alm/handdown/diag` 를 ECU ALM 의 `/api/handdown/diag` 로 넘기고, 받았다는 것은 `POST /alm/handdown/taken` 으로 알립니다 (ECU ALM 이 그 뒤에 바뀐 것을 할 일 목록에 올림).
- 런처가 `/diag/` 로 화면(`dist/index.html`)을 줍니다. 서버나 Node.js 가 필요 없습니다. `get_suite.bat` · `Update.bat` 이 `ECU-ALM-Suite\diaginfo` 로 받고, `make_package.py` 는 옆 폴더에 있으면 묶음에 넣습니다. 다른 폴더면 `--diag-dir` 이나 창에서 지정합니다.

## EOL 스튜디오

- **EOL 스튜디오** (eol-studio 저장소): ECU ALM 의 HWE.1 요구사항 · HWE.2 블록 · HSI 와 AllInOneDesign 이 보낸 설계 결과(커넥터 · 넷 · 레일 · 시험점)에서 EOL 검사 항목, 예상 사이클 타임 · 생산량, 커버리지, 공백, 필요한 SW 지원(DID · 루틴)을 뽑습니다.
- 창을 열 때마다 **ECU ALM 에 열린 프로젝트를 새로 읽습니다** (파일을 내보낼 필요 없음). 열어 둔 채로 ALM 이나 설계가 바뀌면 **ECU ALM 에서 가져오기**를 누릅니다. 켜고 끈 항목 · 고친 시간 · 조건은 프로젝트마다 남습니다.
- **도킹 작업대**: 검사 항목 · 상세 · 시간 · 공백 · 커넥터 핀 등 패널 열한 개를 끌어 나누고 합치고, 창으로 뗄 수 있습니다. 배치는 자동으로 저장됩니다.
- **밝기**: 작업 표시줄의 **화면** 단추(시스템 따라 · 밝게 · 어둡게)를 그대로 따릅니다. EOL 스튜디오를 새 탭으로 열어도 같습니다.
- 요구사항 · 블록 · HSI 의 ID 를 누르면 ECU ALM 창에서 그 항목이 열립니다.
- 런처가 `/eol/` 로 화면(`dist/index.html`)을 주고, 화면이 부르는 `GET /alm/hwpkg` · `GET /alm/hwpkg/design` 을 ECU ALM 의 `/api/hwpkg` · `/api/hwpkg/design` 으로 넘깁니다. 웹 데스크톱에 로그인한 계정의 권한으로 읽기만 하고, ECU ALM 에 쓰는 것은 없습니다. 설계 결과를 읽으려면 `/api/hwpkg/design` 이 있는 ECU ALM 이어야 합니다 (없으면 요구사항만 가져오고 그렇게 알림).
- `get_suite.bat` · `Update.bat` 이 `ECU-ALM-Suite\eol-studio` 로 받고, `make_package.py` 는 옆 폴더에 있으면 묶음에 넣습니다. 다른 폴더면 `--eol-dir` 이나 창에서 지정합니다.

## 안전 분석

- **안전 분석** (safety-analysis 저장소, 비공개): 차량 환경 시뮬레이션 결과로 안전 목표 · ASIL · FTTI 후보와 안전 요구사항을 보여 주는 워크시트입니다. **차량 3D** 화면이 함께 있습니다.
- 차량 3D 의 DADU 상세보기에서 부품을 고르면 AllInOneDesign 의 PCB · 회로도와 ECU ALM 의 그 블록으로 이동합니다.
- 요구사항 ID 를 누르면 ECU ALM 창에서 그 항목이 열립니다. **ALM 내보내기**에서 바뀔 내용을 먼저 보고, 로그인한 계정으로 안전 목표(SG)와 고장 분석(SA) 기록을 ECU ALM 에 넣습니다. 승인된 기록과 요구사항은 바꾸지 않습니다.
- **ALM 내보내기** 탭의 **ECU ALM 입력 확인**은 반대 방향입니다. 이 분석이 참조하는 요구사항이 ECU ALM 에서 바뀌었는지(문장 · ASIL · 미확정 값 · 없어짐)와 시스템 요소를 읽어 기준과 비교합니다 (`GET /alm/handdown/safety?ids=…`). 위험 분석은 바뀌지 않고, **받음으로 표시**하면 ECU ALM 이 그 뒤의 변경을 할 일 목록에 올립니다.
- 런처가 `/safety/` 로 화면(`web/`)을 줍니다. 서버가 필요 없습니다. `get_suite.bat` · `Update.bat` 이 `ECU-ALM-Suite\safety-analysis` 로 받고, 다른 폴더면 `--safety-dir` 이나 창에서 지정합니다.
- 이 저장소(webdesktop)는 공개이므로 분석 데이터는 여기에 넣지 않습니다.

## 음성 기록 · 회의

- **음성 기록** (voice-history 저장소): 말하면 받아써서 대화 이력으로 저장합니다. 런처가 `/voice/` 로 화면을 주고, 창 안에서 마이크를 씁니다(Chrome · Edge). 기록은 이 PC 브라우저에 저장됩니다. 브라우저 음성인식은 소리를 브라우저 회사의 서버로 보냅니다.
- **회의** (meeting-app 저장소): 화상회의 · 화면 공유 · 채팅 · 실시간 받아쓰기 · 회의록. Node.js 서버라서 회의 창을 처음 열 때 런처가 `http://localhost:8780` 에 켜고, 처음 한 번은 npm 으로 라이브러리(ws 등)를 받습니다. 런처를 끄면 같이 꺼집니다. 데이터는 `meeting-app\data` 에 남습니다.
  - 회사망: npm 에 Windows 가 믿는 인증서(회사 HTTPS 검사 인증서 포함)와 Windows 프록시 설정을 넘겨 줍니다. 그래도 인증서 오류가 나면 pip 의 trusted-host 처럼 인증서 검사 없이 한 번 더 받습니다. 이때도 받은 파일은 `package-lock.json` 의 sha512 해시로 확인하므로 바뀐 파일은 거부됩니다(`set ECUALM_NPM_STRICT=1` 이면 다시 받지 않음).
  - Node.js 20 이상이 필요합니다. 없으면 창에 설치 명령이 나옵니다 (Windows: `winget install -e --id OpenJS.NodeJS.LTS --source winget`).
  - 이 PC 에서만 들어오게(127.0.0.1) 켭니다. 다른 PC 와 회의하려면 HTTPS 와 TURN 이 필요합니다 (meeting-app 의 README).
  - 회의 계정은 회의 앱의 계정입니다(ECU ALM 계정과 따로).
- 두 저장소 모두 `get_suite.bat` · `Update.bat` 이 다른 저장소와 같이 최신으로 받습니다. 폴더는 `ECU-ALM-Suite\voice-history`, `ECU-ALM-Suite\meeting-app` 입니다. 다른 곳에 있으면 `--voice-dir` · `--meet-dir` 또는 창에서 폴더를 지정합니다.

## TestAutoStudio (SW 시험 자동화)

test-automation-studio 저장소의 `TestAutoStudio` 폴더: TRACE32 · CANoe · CANape 로 SW 시험을 자동 실행하는 도구의 웹 대시보드(Flask, `swts_web_server.py`)입니다.

- 앱 모음의 **TestAutoStudio** 를 처음 열 때 런처가 서버를 켜고(http://localhost:5000) 창 안에 띄웁니다. 런처를 끄면 같이 꺼집니다. **↗ 새 탭**으로 크롬에서 따로 열 수 있습니다.
- 장비(T32 · 전원 · 릴레이)를 다루는 서버라 **이 PC 에서만** 들어오게(`127.0.0.1`) 켭니다. 팀에 공유하는 Web Terminal 은 지금처럼 그 폴더의 `run_web_terminal.bat` 으로 켭니다.
- 그 포트에 TestAutoStudio 가 이미 켜져 있으면(`run_web.bat`) 건드리지 않고 그대로 보여 줍니다. 다른 프로그램이 쓰고 있으면 알려 주니 `--tas-port` 로 바꿉니다.
- **라이브러리**: 그 폴더의 `.venv` → 런처의 Python 순으로 `requirements.txt` 의 것이 다 있는지 보고, 없으면 그 폴더에 `.venv` 를 만들어 설치합니다(처음 한 번, 몇 분). 회사망에서는 ECU ALM 과 같은 순서로 다시 시도합니다. 로그는 `webdesktop\testautostudio.log`.
- 서버가 켜질 때 브라우저 새 탭을 여는 것만 막고, TestAutoStudio 의 코드는 고치지 않고 그대로 실행합니다.
- 폴더는 `--tas-dir` 옵션, `TAS_DIR` 환경 변수, `launcher.json` 의 `tas_dir`, 이 폴더 옆의 `test-automation-studio\TestAutoStudio` · `TestAutoStudio` 순서로 찾고, 못 찾으면 창에서 경로를 입력합니다.
- `get_suite.bat` · `Update.bat` 이 다른 저장소와 같이 받습니다. 설정(`tas_config.json` 등) · 시험 결과 · `.venv` 는 그 폴더의 `.gitignore` 에 있어 업데이트해도 남습니다.
- 런처 API: `GET /api/tas/status`, `POST /api/tas/start` · `stop` · `config`.
- **ECU ALM 연결**: 창의 **ECU ALM** 탭에서 SWE.6 · SYS.4 · SYS.5 · HWE.3 · HWE.4 시험 케이스를 받아 돌리고, 결과를 테스트 세션으로 보냅니다. UT/IT Studio 처럼 웹 데스크톱에 로그인한 계정의 권한으로 TestAutoStudio 서버가 ECU ALM 에 직접 묻고 보내며, 런처는 그 주소만 `ECUALM_URL` 로 알려 줍니다. 보낸 뒤에는 열린 ECU ALM 창이 새로 읽습니다. `run_web.bat` 으로 따로 켠 서버는 기본 주소(8765 포트)로 묻습니다.
- **AI 비서**: 장비 연결 · 실행 상태 · 결과 · 이력을 읽고, 승인하면 ECU ALM 의 시험이나 사양을 실행하거나 멈추고, 결과를 ECU ALM 에 보냅니다(`docs/assistant.md`). 실제 장비가 움직이는 실행은 매번 따로 묻습니다. 장비를 직접 다루는 일은 비서에게 주지 않았습니다.
- 로그인은 따로입니다(로컬 대시보드는 로그인이 없음).

## UT/IT Studio (SWE.4 유닛 시험 · SWE.5 통합 시험)

[sw_ut_it](https://github.com/comedy1982-spec/sw_ut_it) 저장소: C 소스를 읽어 유닛 시험(구문 · 분기 · MC/DC)과 통합 시험(모듈을 실제로 함께 링크, 함수 · 호출 커버리지)을 만들고 이 PC 에서 실행하는 도구입니다.

- 앱 모음의 **UT/IT Studio** 를 처음 열 때 런처가 서버를 켜고(http://localhost:5050) 창 안에 띄웁니다. 런처를 끄면 같이 꺼집니다. 이 PC 에서만 들어오게(`127.0.0.1`) 켭니다.
- **라이브러리**(flask · libclang · z3-solver)는 TestAutoStudio 와 같은 방식으로, 없으면 그 폴더에 `.venv` 를 만들어 설치합니다. 로그는 `webdesktop\utitstudio.log`.
- **실측에는 clang 18 이상이 필요합니다** (llvm-profdata · llvm-cov 포함). Windows 는 llvm-mingw 를 `%USERPROFILE%\llvm-mingw-…` 에 풀어 두면 찾습니다. 없으면 창에 이유가 나오고, 커버리지 숫자와 판정은 내지 않습니다.
- 폴더는 `--utit-dir` 옵션, `UTIT_DIR` 환경 변수, `launcher.json` 의 `utit_dir`, 이 폴더 옆의 `sw_ut_it` 순서로 찾고, 못 찾으면 창에서 경로를 입력합니다. 포트는 `--utit-port`.
- `get_suite.bat` · `Update.bat` 이 다른 저장소와 같이 받습니다. 확정한 기대값과 시나리오(`sw_ut_it\data`)는 업데이트해도 남습니다.
- 런처 API: `GET /api/utit/status`, `POST /api/utit/start` · `stop` · `config`.
- **ECU ALM 연결**: 창의 **ECU ALM에서 받기**로 SW 유닛과 SWE.4 · SWE.5 시험 케이스를 받고, **ECU ALM에 보내기**로 확정한 시험의 결과와 커버리지를 보냅니다. 웹 데스크톱에 로그인한 계정(ECU ALM 쿠키)의 권한으로 UT/IT Studio 서버가 ECU ALM 에 직접 묻고 보내며, 런처는 그 주소만 환경 변수 `ECUALM_URL` 로 알려 줍니다. 보낸 뒤에는 열린 ECU ALM 창이 새로 읽습니다.
- **AI 비서**: 함수마다 시험 상태와 커버리지를 읽고, 승인하면 시험을 이 PC 에서 돌리고 결과를 ECU ALM 에 보냅니다. 보낸 것은 되돌릴 수 있습니다(`docs/assistant.md`).

## GitStudio (Git · Pull Request)

[git-studio](https://github.com/comedy1982-spec/git-studio) 저장소: SourceTree 처럼 쓰는 Git 화면입니다. ECU ALM 의 변경 요청(CR) · 문제 · 요구사항에서 브랜치를 만들고, 그 건으로 바뀐 코드의 pull request 초안을 ALM 내용과 연결해 씁니다.

- 앱 모음의 **GitStudio** 를 처음 열 때 런처가 서버를 켜고(http://localhost:8770) 창 안에 띄웁니다. 런처를 끄면 같이 꺼집니다. Python 표준 라이브러리와 `git` 명령만 써서 받을 라이브러리가 없습니다. Git 이 없으면 창에 그렇게 나옵니다.
- **로그인을 같이 씁니다**: 웹 데스크톱에 로그인한 ECU ALM 계정으로 GitStudio 가 ALM 을 읽고 씁니다(브라우저의 `ecualm_sid` 쿠키). 토큰을 넣을 필요가 없고, ALM 에 남는 pull request 코멘트가 그 사람 이름으로 남습니다. ECU ALM 주소는 런처가 넘깁니다.
- 폴더는 `--gitstudio-dir` 옵션, `GITSTUDIO_DIR` 환경 변수, `launcher.json` 의 `gitstudio_dir`, 이 폴더 옆의 `git-studio` 폴더 순서로 찾고, 못 찾으면 GitStudio 창에서 경로를 입력합니다. 포트는 `--gitstudio-port`.
- `get_suite.bat` · `Update.bat` 이 다른 저장소와 같이 받습니다. 연 저장소 목록과 GitHub 토큰은 사용자 폴더의 `~/.gitstudio` 에 있어 업데이트해도 남습니다.
- 런처 API: `GET /api/gitstudio/status`, `POST /api/gitstudio/start` · `stop` · `config`.
- **AI 비서**: 저장소 상태 · 커밋 이력을 읽고, 승인하면 fetch · pull · 스테이지 · 커밋 · push · 브랜치 바꾸기를 합니다. 코드 내용은 읽지 않고, 강제 푸시 · 되돌리기 · 지우기는 하지 못합니다(`docs/assistant.md`).

## MISRA C 검사 (MISRA C Rule Checker)

[MisraCheck](https://github.com/comedy1982-spec/MisraCheck) 저장소 (받는 폴더 이름은 `misrac-rule-checker`): C 소스 폴더에서 MISRA C:2012 규칙 13개의 위반과 실행 오류 의심을 찾아 코드 · 이유 · 고치는 방법을 보여 주고, 편차 사유와 보고서(HTML · CSV · JSON)를 관리합니다.

- 앱 모음의 **MISRA C 검사** 를 처음 열 때 런처가 서버를 켜고(http://localhost:8795) 창 안에 띄웁니다. 런처를 끄면 같이 꺼집니다. 받을 라이브러리도, 컴파일러도 필요 없습니다.
- 편차의 '처리한 사람' 칸은 로그인한 이름으로 채워집니다.
- 폴더는 `--misra-dir` 옵션, `MISRA_DIR` 환경 변수, `launcher.json` 의 `misra_dir`, 이 폴더 옆의 `misrac-rule-checker` · `MisraCheck` 폴더 순서로 찾고, 못 찾으면 창에서 경로를 입력합니다. 포트는 `--misra-port`.
- `get_suite.bat` · `Update.bat` 이 다른 저장소와 같이 받습니다. 프로젝트 목록과 편차는 사용자 폴더의 `~/.misrac-rule-checker` 에 있어 업데이트해도 남습니다. 로그는 `webdesktop\misrac.log`.
- **ECU ALM 연결**: 창의 **ECU ALM에 보내기**로 검사 결과를 SW 유닛별로 보내면 ECU ALM 의 SWE.4 유닛 검증에 도구 · 적용한 규칙 · 코드 버전과 함께 남습니다. 웹 데스크톱에 로그인한 계정(ECU ALM 쿠키)의 권한으로 검사기 서버가 직접 보내며, 런처는 그 주소만 환경 변수 `ECUALM_URL` 로 알려 줍니다. 일부 규칙만 보는 검사라 지적이 0건이어도 정적 분석 합격으로 기록되지 않습니다.
- 런처 API: `GET /api/misra/status`, `POST /api/misra/start` · `stop` · `config`.
- AI 비서는 아직 이 창을 여는 것까지만 합니다.

## 창 · 작업 표시줄 · 좁은 화면

- **밝기**: 창 테두리 · 제목 표시줄 · 작업 표시줄 · 메뉴 · 찾기와 기본 앱, 그리고 웹 데스크톱에서 여는 모든 툴이 [화면] 단추(밝게 / 어둡게 / 시스템 따라) 하나를 따릅니다. 툴 안의 밝기 단추를 눌러도 웹 데스크톱과 모든 툴이 함께 바뀝니다. 새 탭으로 연 툴은 그 툴에서 고른 값, 없으면 웹 데스크톱의 값입니다. 규칙은 `shared/aio-theme.js` 한 곳에 있고 툴마다 같은 사본을 둡니다(`tests/test_theme_titles.py` 가 견줍니다).
- **제목 표시줄**: 왼쪽에 앱 아이콘, 오른쪽에 단계 칩(SYS.2 …). 단계 색은 제목 표시줄 위쪽 띠로 보여 줍니다.
- **우클릭 메뉴**: 제목 표시줄 · 작업 표시줄의 창 단추 → 최소화 · 최대화 · 왼쪽/오른쪽 절반 · 화면 나누기 · 다른 모니터로 · 고정 · 같은 앱 창 모두 닫기 · 닫기. 바탕 → 화면 나누기, 바둑판 · 계단식 정렬, 모든 창 최소화, 밝기, 단축키. 키보드는 Shift+F10 또는 메뉴 키.
- **고정한 앱**: 작업 표시줄 왼쪽의 앱 아이콘. 창이 없으면 열고, 하나면 앞으로 · 최소화, 여럿이면 창 목록(숫자 배지). 우클릭 메뉴로 고정 · 빼기.
- **단축키**: Alt+` 창 고르기(손을 떼면 그 창), Ctrl+Alt+D 모두 최소화, ? 단축키 목록. 툴 창 안에 입력이 가 있으면 그 툴이 키를 받으므로 바탕이나 제목 표시줄을 한 번 누른 뒤 씁니다.
- **좁은 화면(폭 760px 미만)**: 창은 하나씩 전체 화면이고, 아래 막대가 홈 · 열린 창 · AI 비서입니다. [열린 창]에서 카드를 누르면 그 창으로, ✕ 나 옆으로 밀면 닫힙니다.

## 창 안의 창 · 다른 모니터로 내보내기

- ECU ALM이 새 창으로 열던 화면(항목 창, AI 대화창, 작업대 새 창, 프로세스 가이드)은 웹 데스크톱 안에서는 **데스크톱 창**으로 열립니다. 항목 창은 하나를 계속 쓰고(다른 항목을 누르면 그 창의 내용이 바뀜), 작업 표시줄 · 최소화 · 크기 조절이 그대로 됩니다.
- 이런 창의 제목줄 **⧉** 를 누르면 그 창이 브라우저 창으로 빠져나갑니다. 두 번째 모니터로 옮겨 놓고 쓰는 용도입니다. 크롬 · 엣지에서 "창 관리" 권한을 허용하면 다음부터는 다른 모니터 가운데에 바로 놓입니다(처음 한 번 묻습니다). 팝업이 차단되어 있으면 창은 그대로 남고 제목줄에 알립니다.
- 내보낸 창도 ECU ALM 원래 창과 계속 연동됩니다(같은 PC의 같은 주소끼리 주고받는 통로). 다만 브라우저 창이라 데스크톱의 작업 표시줄에는 나타나지 않습니다.
- 데스크톱은 ECU ALM 창이 요청한 주소가 그 ECU ALM의 화면(`/`, `/guide`)일 때만 엽니다.

## 첫 화면 (크롬 새 탭처럼)

웹 데스크톱을 열면 창 없이 첫 화면이 나옵니다.

- **가운데 AI 입력창**: 쓰고 Enter(또는 **AI 비서**)를 누르면 AI 비서 창에 그대로 보냅니다. AI 비서 창이 이미 열려 있으면 그 창으로 갑니다. AI가 연결되어 있지 않으면 "ECU ALM 실행해"처럼 창을 여는 말만 바로 하고, 다른 글은 AI 비서 창의 입력칸에 남기고 연결하는 순서를 보여 줍니다. 돋보기는 쓴 글자로 찾기(Ctrl+K)를 엽니다.
- **말로 입력(마이크)**: 누르고 한국어로 말하면 입력칸에 글자가 차고, 다 말하면 AI 비서에게 보냅니다. 다시 누르면 멈추고 Esc 는 보내지 않고 멈춥니다. 브라우저의 음성 인식(크롬 · 엣지)을 쓰므로 말소리는 브라우저 회사의 음성 인식 서버(크롬은 Google, 엣지는 Microsoft)로 보내져 글자로 바뀝니다. 회사망에서 그 서버가 막혀 있으면 안내가 나옵니다. 파이어폭스처럼 지원하지 않는 브라우저에서는 단추가 흐리게 바뀝니다.
- **그림 붙이기**: 그림 단추로 파일을 고르거나, 입력칸에 Ctrl+V 로 캡처한 그림을 붙여넣거나, 입력칸에 끌어다 놓습니다(PNG · JPG · WEBP · GIF, 4장까지, 긴 변 1568px 로 줄임). 작은 미리보기의 ✕ 로 뺄 수 있고, 글과 함께 AI 비서에게 보냅니다. 그림은 'AI 연결'에 설정한 AI 서버로 갑니다(OpenAI 호환 서버는 그림을 읽는 모델이어야 함). 다음 요청부터는 그림을 다시 보내지 않습니다.
- **바로가기**: 처음에는 ECU ALM · AllInOneDesign · AllInOneCode · AI 비서 · 총괄 · 브라우저가 있습니다. 한 번 눌러 엽니다. 마우스를 올리면 나오는 ✕ 로 빼고, **바로가기 추가**로 다른 앱을 넣습니다(최대 16개 — 한 줄에 여덟 개씩 두 줄, 이 PC 브라우저에 기억).
- **오른쪽 위 ⋮⋮⋮**: 모든 앱.
- 가운데 글자는 **AllInOne AI** 시안(고리 안의 회로 · 코드 · 톱니 아이콘)을 SVG로 다시 그린 것입니다. 'AllInOne' 글자 색만 밝기에 따라 바뀝니다.
- **앱 아이콘**: 모든 앱이 3D 마이크로 테크 시안에서 떼어 낸 그림(`icons/<앱>.png`, 192px, 배경 투명)을 씁니다. 바로가기 · 모든 앱 · 시작 메뉴 · 작업 표시줄 · 창 제목 · 총괄 · AI 비서의 작업 단계 · 툴을 켜는 화면에 같은 그림이 나옵니다. 바꾸려면 그 PNG 를 바꿉니다.
- 툴 자신의 탭 아이콘과 제목 옆 그림은 `icons/96/<앱>.png`(96px) 의 사본입니다. 그림을 바꿀 때는 여기 두 벌을 고친 뒤 각 저장소의 사본에 그대로 복사합니다(`tests/test_icons.py` 가 비교). AllInOneDesign · DiagStudio · EOL 스튜디오는 복사한 뒤 빌드합니다.
- 바탕 밝기는 작업 표시줄의 **화면** 단추(시스템 따라 · 밝게 · 어둡게)를 따릅니다.
- **위젯**: 바탕에 얹는 작은 판입니다. 아래 '위젯'에 있습니다.
- **부드러운 움직임**: 새 창은 조금 작게 떠올라 제 크기로 커지고(0.28초), 닫는 창은 작아지며 흐려집니다(0.2초). 최소화한 창은 작업 표시줄의 그 창 단추로 들어가고, 되돌리면 그 단추에서 나옵니다. 반쪽 · 최대화로 붙이기와 떼기도 이어서 움직이고, 움직이는 중에 다시 누르면 지금 보이는 자리에서 방향만 바뀝니다. 메뉴 · 찾기 · 앱 모음, 밝기 바꾸기, 바로가기에 마우스 올리기는 0.1~0.2초 동안 바뀝니다. 위치 · 투명도(transform · opacity)만 움직여 창 안 화면을 다시 그리지 않고, 창 상태는 바로 바뀐 뒤 그림만 따라가므로 조작이 기다려지지 않습니다. 창을 끄는 동안과 크기 조절은 지금처럼 즉시 따라옵니다. 운영체제에서 '애니메이션 효과'를 끄면(동작 줄이기) 창이 움직이지 않고 짧게 흐려지며 나타나고 사라집니다. 시간은 `index.html` 의 `Motion`(OPEN · CLOSE · BAR · MOVE)에서 바꿉니다.

## 위젯

첫 화면 오른쪽 위의 **위젯** 단추(앱 모음 옆)나 바탕 우클릭 → **위젯 넣기 · 빼기**로 고릅니다. 처음에는 달력과 ECU ALM 챙길 일이 있습니다.

| 위젯 | 내용 |
|---|---|
| 시계 | 시각과 날짜. 공휴일이면 날짜 옆에 이름이 나옵니다 |
| 달력 | 이번 달. 한국 공휴일은 일요일처럼 빨간 날로 나오고, 날짜를 누르면 공휴일 이름이 나옵니다. ECU ALM 일정이 끝나는 날에 점이 찍히고(지난 날은 빨간 점), 날짜를 누르면 그날 끝나는 작업이, 일정이 없는 날은 다음 공휴일이 나옵니다 |
| 메모 | 메모장의 메모를 바탕에서 바로 씁니다(여러 개 가능). 우클릭하면 다른 메모로 바꿉니다. 위젯을 빼도 메모는 메모장에 남습니다 |
| ECU ALM 챙길 일 | ECU ALM 의 [알림]과 같은 목록: 내 항목의 변경 · 재검토 · 다가온 기한 · 할 일. 누르면 ECU ALM 에서 그 항목이 열립니다 |
| 프로젝트 일정 | 진척, 기한이 지난 작업과 곧 끝나는 작업 · 마일스톤 |
| 단계별 승인 | ASPICE 단계마다 승인된 항목 수와 재검토 수. 누르면 그 단계가 창으로 열립니다 |
| PC 상태 | 이 PC의 CPU 사용률과 **툴들이 쓰는 메모리**. 툴 메모리는 런처가 켠 툴 서버(그 서버가 띄운 프로그램 포함), 따로 켜 둔 같은 툴 서버, 웹 데스크톱 자신을 더한 값이고, 많이 쓰는 것부터 하나씩 보여 줍니다. 값은 작업 관리자의 '메모리'와 같은 기준이라 더해도 겹치지 않습니다. PC 전체 메모리는 아래에 작게(75% 부터 주황, 90% 부터 빨강), 지난 2분의 CPU · PC 메모리는 선으로 나옵니다. **툴의 화면은 브라우저 안에서 돌아 툴별로 나눌 수 없어 합계에 넣지 않습니다** (Windows 에서는 그 브라우저 전체를 따로 보여 줌, 다른 탭 포함). AllInOneDesign · AllInOneCode · DiagStudio · EOL 스튜디오 · 안전 분석 · 음성 기록은 서버가 따로 없어 목록에 나오지 않습니다. 읽지 못하면 그 까닭을 적습니다. 런처가 읽어 주므로(`GET /api/system/usage`, 2초마다, 화면이 보일 때만) 시작 스크립트로 열었을 때만 나옵니다. Windows · Linux · macOS, 표준 라이브러리만 씁니다 |

- **옮기기**: 위젯 위쪽의 이름을 끕니다. 이름을 한 번 누른 뒤 화살표 키로도 옮깁니다(Shift 는 크게). **빼기**: 마우스를 올리면 나오는 ✕, 우클릭 메뉴, 또는 Delete.
- 자리는 이 PC 브라우저에 기억합니다(localStorage `webdesktop.widgets`). 가까운 쪽 끝에서 잰 거리라 창 크기가 바뀌어도 그쪽에 붙어 있습니다.
- 바탕 폭이 1080px 보다 좁으면 바로가기 아래에 줄지어 놓이고, 끌면 차례가 바뀝니다.
- **공휴일**: 공휴일에 관한 법률과 관공서의 공휴일에 관한 규정(2026. 4. 28. 개정)을 따라 셈합니다. 2026년부터 공휴일인 노동절 · 제헌절과 대체공휴일이 들어 있고, 설날 · 부처님오신날 · 추석은 2030년까지 월력요항과 맞춘 표를, 그 뒤는 브라우저의 한국 음력을 씁니다. 선거일과 임시공휴일은 그때그때 정해지므로 `index.html` 의 `KR_EXTRA` 에 한 줄 보태야 나옵니다(지금은 2028년 국회의원선거일까지).
- ECU ALM 내용은 웹 데스크톱에 로그인한 계정이 볼 수 있는 것만, 지금 고른 프로젝트 것으로 나옵니다. 로그인하기 전에는 위젯이 보이지 않고, 로그아웃하면 읽어 둔 내용을 지웁니다.
- 화면을 쓰고 있을 때만 3분마다 새로 읽습니다. 자리를 비우면 읽지 않으므로 ECU ALM 의 로그인 유지 시간이 늘어나지 않습니다. 바로 읽으려면 ↻ 를 누릅니다.
- 위젯을 더 만들려면 `index.html` 의 `WIDGETS` 에 항목을 넣습니다.

## 화면 분할 · 화면 나누기 · 찾기 · 단계 색 묶기 · 세로 작업 표시줄

크롬의 화면 분할 · 탭 검색 · 탭 그룹 · 세로 탭을 데스크톱 창에 맞게 옮긴 것입니다.

- **화면 분할**: 창의 제목 표시줄을 바탕화면 왼쪽 · 오른쪽 끝으로 끌면 반씩 차지하고, 위 끝으로 끌면 최대화됩니다. 한쪽에 붙이면 남은 반쪽에 놓을 창을 고를 수 있습니다. 붙은 창을 끌어 떼면 원래 크기로 돌아옵니다. 키보드: Alt+[ (왼쪽) · Alt+] (오른쪽), 다시 누르면 원래대로.
- **화면 나누기**: 작업 표시줄의 네 칸 단추, Alt+\\ (한글 자판은 ₩ 키), 또는 바탕 · 제목 표시줄 우클릭 → **화면 나누기…**. AllInOneDesign 의 '새 창 레이아웃'과 같은 차례로 고릅니다.
  - 자주 쓰는 배치(1×1 · 1×2 · 1×4 · 2×2)나 표에서 칸 수를 고릅니다(최대 2×4, 8칸).
  - 칸마다 놓을 창은 자동으로 채워집니다: 전에 그 칸에 놓았던 앱, 나머지 열린 창(최근에 쓴 차례), 그래도 남으면 고정한 앱을 새로 엽니다. 칸마다 다른 창 · 새로 열 앱 · 비워 두기로 바꿀 수 있고, 다른 칸에 있는 창을 고르면 두 칸이 서로 바뀝니다.
  - **나누기**를 누르면 창이 칸으로 옮겨 갑니다. 칸에 없는 창은 닫지 않고 최소화합니다.
  - 칸의 창은 제목을 두 번 누르면 최대화되고, 다시 두 번 누르면 그 칸으로 돌아갑니다. 끌거나 우클릭 → **칸에서 떼기**로 떼면 원래 크기가 됩니다.
  - 마지막에 고른 칸 수와 앱은 이 PC 브라우저에 기억합니다(localStorage `webdesktop.layout`). 좁은 화면(폭 760px 미만)에는 없습니다.
- **찾기**: Ctrl+K 또는 Ctrl+Shift+A, 작업 표시줄의 [찾기]. 열린 창 · 최근에 닫은 창(다시 열기) · 앱 · ECU ALM 항목(ID · 제목, 웹 데스크톱에 로그인한 계정으로)을 한곳에서 찾아 엽니다. 툴 창 안에 입력이 가 있으면 그 툴이 키를 받습니다(ECU ALM 안의 Ctrl+K 는 ECU ALM 의 AI 창).
- **단계 색으로 묶기** ([보기] 메뉴): ECU ALM · AllInOneDesign · AllInOneCode 창이 알린 단계 색이 같은 창끼리 모으고, 앞에 단계 이름표와 창 수를 붙입니다. 이름표를 누르면 접고 폅니다.
- **세로 작업 표시줄** ([보기] 메뉴): 창 목록을 왼쪽 세로로 둡니다. 오른쪽 끝을 끌어 너비를 바꿉니다.

보기 설정은 브라우저에 저장됩니다(localStorage `webdesktop.view`).

## 배포 묶음 만들기 (make_package.py)

웹 데스크톱과 연결된 도구(ECU ALM · AllInOneDesign · AllInOneCode)를 받아서 풀고 바로 쓰는 zip 하나로 묶습니다.

```
python make_package.py                                    # 옆 폴더의 Alm · pcb-viewer · allinonecode → dist/ECU-ALM-Suite-<날짜>.zip
python make_package.py --project DADU=../Alm/projects/DADU   # ECU ALM 프로젝트(데이터)를 함께 넣기
python make_package.py --wheels ../Alm/ecualm-wheels-win64.zip   # 인터넷이 막힌 PC 용 라이브러리 묶음 포함
```

- 묶음 안의 폴더 배치는 위 '실행'과 같고, 맨 위에 `Start.bat` · `start.sh` · `Start.command` · `README.txt` · `VERSIONS.txt`가 들어갑니다.
- 저장소에 올라간 파일만 담습니다(테스트 제외). 가상환경 · 캐시 · `launcher.json` · `.alm/secrets.json` · DB 백업은 들어가지 않습니다.
- 화면 라이브러리(`vendor/`)를 미리 받아 넣어, 받은 PC에서는 cdnjs가 막혀 있어도 화면이 동작합니다.
- `--project`로 넣는 프로젝트 DB는 사본을 만들어 로그인 세션과 API 토큰을 지운 뒤 담습니다. 고객 자료가 들어 있으면 `--notice "…"`로 README에 주의 문구를 넣으세요.
- AllInOneDesign은 빌드 결과(`dist/index.html`)가 있어야 합니다.

## 앱

| 앱 | 내용 |
|---|---|
| AI 비서 | 웹 데스크톱 전체를 맡는 비서 창입니다. ECU ALM · AllInOneDesign · AllInOneCode · DiagStudio · SW DFMEA · 안전 분석을 읽고, 화면을 열고, 명령을 내립니다. 여러 툴에 걸친 일은 계획을 먼저 보여 주고 순서대로 합니다. 바꾸는 일이 둘 이상이면 시작하기 전에 계획을 고치고, 빼고, 순서를 바꿀 수 있습니다. 한 단계가 실패하면 그 단계와 이어진 일만 멈추고 나머지는 계속하며, 거절하면 거기서 모두 멈춥니다. 끝내지 못한 일과 까닭은 답 아래에 나오고, [이어서 하기]로 이어 갑니다. 데이터가 바뀌는 단계는 지금 값과 바꿀 값을 보고 이 창에서 승인해야 실행됩니다. 여러 개를 바꿀 때는 카드 하나에서 골라 승인합니다. 승인한 것은 [변경 기록]에 남고, 되돌릴 수 있는 것은 거기서 되돌립니다. 답에 나온 ID 를 누르면 그 툴에서 열립니다. ID · 임계값 · 등급은 말한 것이나 툴에서 읽은 것만 쓰고, 답 아래에 읽은 곳과 바꾼 것을 적습니다. 창의 [할 수 있는 일]에 툴마다 시킬 수 있는 일이 있습니다. 자세한 구조는 [docs/assistant.md](docs/assistant.md)에 있습니다. |
| 총괄 | AI 비서와 툴이 어떻게 이어졌고 지금 무엇을 하는지 한 화면에 보여 줍니다. 위에는 비서가 하는 일(계획 → 맡기기 → 승인 → 답)과 비서가 데이터를 옮길 수 있는 여섯 툴(안전 분석 · AllInOneDesign · DiagStudio · ECU ALM · AllInOneCode · SW DFMEA), 가운데에는 툴끼리 오가는 데이터, 아랫줄에는 비서가 돌리고 결과를 ECU ALM 에 보내는 시험 툴(UT/IT Studio · TestAutoStudio), 자기 화면에서 ECU ALM 과 주고받는 툴(MISRA C 검사 · EOL 스튜디오 · GitStudio)과 연결 없이 비서가 쓰는 앱(회의 · 음성 기록)이 있습니다. ECU ALM 프로젝트의 단계 전개가 어디까지 왔는지도 위쪽에 나오고, [단계별 보기]로 14단계를 모두 봅니다. **[ASPICE 전체 흐름]**은 고객 요구사항에서 시험 · 지원까지 걸음마다(요구 · 설계, 검증, 지원 · 관리) 어느 툴이 ECU ALM 과 무엇을 주고받는지 — 방향, 입력, 출력, 이어짐 · 일부 · 아직 없음 — 와 ECU ALM 안의 조력자 수, 프로젝트의 전개 숫자를 보여 줍니다. ECU ALM 의 조력자 지도(`/api/helpers`)에서 읽기만 하고, 툴 이름을 누르면 그 창이 열립니다. AI 비서 창의 [총괄]이나 바로가기로 엽니다. 진행은 비서가 실제로 한 일만 보이고, [예시 보기]는 예시라고 적힙니다. 툴의 AI가 안에서 한 일, 한 툴에서 읽어 다른 툴에 넣은 값, 되돌린 것도 보입니다. [지난 요청]에서 최근 30개를 다시 열어 봅니다(로그인한 사람마다, 이 브라우저에). 예전 ASPICE 총괄(단계별 작성 · 추적성 · 승인)은 ECU ALM이 맡고, 그때 만든 내용은 [예전 총괄 내용]에서 보고 CSV로 내려받습니다. **툴과 선의 설명**: 윗줄의 툴 상자에는 하는 일 한 줄과 함께 다른 툴에서 받는 것 · 다른 툴에 내는 것이 한 줄씩 적혀 있습니다. 툴의 ⓘ 를 누르면 그 툴이 하는 일, 받는 것 · 내는 것(어느 툴과 무엇을), ASPICE 걸음별로 ECU ALM 과 주고받는 것(입력 · 출력 · 이어졌는지 · 비서가 하는지 그 툴의 화면에서 하는지)이 나오고, 선의 글을 누르면 그 선이 어느 쪽으로 무엇을 나르는지와 걸음별 상세가 나옵니다. 걸음별 내용은 ECU ALM 의 조력자 지도에서 그때 읽고, ECU ALM 이 꺼져 있어도 그림에 있는 것은 보입니다. 툴 상자를 누르면 전처럼 그 창이 열립니다. **단계별 조력**: [ASPICE 전체 흐름] 맨 위의 V 그림은 왼쪽에 요구 · 설계 걸음(SYS.1 → SWE.3)이 내려가고 오른쪽에 그 짝의 검증 걸음이 올라오며(짝은 ASPICE 대로: SYS.1 ↔ VAL.1, SYS.2 ↔ SYS.5, SYS.3 ↔ SYS.4, HWE.1 ↔ HWE.4, HWE.2 ↔ HWE.3, SWE.1 ↔ SWE.6, SWE.2 ↔ SWE.5, SWE.3 ↔ SWE.4. 한 걸음으로 묶인 V4 · V5 는 여러 줄에 걸친 상자 안에 프로세스 이름표로 나뉘어 선을 받음), 아래 줄은 걸음 전체에 걸친 지원(기능 안전 · 추적 · 형상 · 변경 · 지휘)입니다. 걸음마다 ECU ALM 이 해 주는 것, 같이 쓰는 툴, 이어짐 · 일부 · 아직 없음의 수가 적혀 있고, 누르면 그 걸음의 조력자가 줄마다(판단 · 작성 · 계산 · 점검 · 문서, 무엇을 내는지) 툴과 주고받는 것과 함께 나옵니다. 내용은 ECU ALM 의 조력자 지도에서 그때 읽습니다. |
| AI 연결 | AI 비서와 툴이 쓸 LLM(Claude API 또는 OpenAI 호환 서버)을 정하고 시험합니다. |
| 문제 접수함 | AI 비서로 일하다 안 되거나 고쳤으면 하는 것을 접수하고 확인하는 곳입니다. AI 비서 창의 **문제 접수**에 제목과 내용을 적으면, 그 창에서 한 일의 흐름 · 오류 · 화면과 툴의 상태가 함께 남습니다. 요청이 실패하면 답 아래에 **이 문제 접수**가 나오고, "이 문제 접수해줘"라고 말해도 양식이 열립니다. 누구나 자기가 접수한 것과 관리자의 답을 보고, 관리자(ECU ALM 의 관리자 계정)는 모든 접수를 보며 상태(접수 · 확인 중 · 해결 · 보류)와 답을 적습니다. 관리자에게는 접수할 때의 툴 상태 · 받은 버전 · 런처 로그 끝부분이 함께 보이고, **글로 복사** · **묶음 내려받기**로 이슈나 개발 도구에 넘길 수 있습니다. 자세한 것은 [docs/assistant.md](docs/assistant.md)의 '문제 · 개선 접수'. |
| ECU ALM | 바로가기를 누르면 ECU ALM 서버를 자동으로 켜고 창 안에 띄웁니다. 첫 화면은 여러 화면을 패널로 놓고 함께 보는 워크벤치이고, 밝기는 웹 데스크톱을 따릅니다. 위의 **기존 화면**을 누르면 예전 화면으로 바뀌고 다음에도 그 화면으로 열립니다. 웹 데스크톱을 localhost가 아닌 곳에서 열면 주소 입력과 새 탭 열기 런처로 바뀝니다. 폰처럼 다른 기기에서 열 때는 PC의 IP 주소를 입력하고, ALM을 `ecualm serve --host 0.0.0.0`으로 실행합니다. |
| AllInOneDesign | 회로·PCB 설계 도구([pcb-viewer](https://github.com/comedy1982-spec/pcb-viewer))를 창 안에 띄웁니다. 내 PC에서 시작 스크립트로 열었을 때만 동작합니다. ECU ALM 창과 아래처럼 주고받습니다. |
| AllInOneCode | ECU ALM의 SWE.1~3·HSI로 C 코드와 유닛 테스트를 만드는 도구(allinonecode 저장소)를 창 안에 띄웁니다. 내 PC에서 시작 스크립트로 열었을 때만 동작합니다. ECU ALM 창과 아래처럼 주고받습니다. |
| 엑셀 | 수식(사칙연산, 비교, `&`, 셀·범위 참조)과 SUM·AVERAGE·MIN·MAX·COUNT·COUNTA·PRODUCT·IF·AND·OR·NOT·ROUND·ABS·SQRT·CONCAT·LEN·UPPER·LOWER를 지원합니다. .xlsx/.xls/.csv를 열고 .xlsx로 저장합니다(SheetJS를 cdnjs에서 필요할 때 불러옴). 엑셀과 복사·붙여넣기로 주고받을 수 있습니다. |
| 브라우저 | 주소창이 있는 iframe 브라우저입니다. 로컬 서버는 창 안에 열리고, 다른 페이지 안에 뜨는 걸 막아 둔 사이트(구글, 네이버 등)는 `↗ 새 탭`으로 엽니다. |
| 메모장 | 여러 메모를 브라우저(localStorage)에 자동 저장합니다. |
| 계산기 | 키보드 입력을 지원합니다. |
| 터미널 | `help`, `ls`, `open <앱>`(예: `open aod`, `open aic`), `web <주소>`, `calc <수식>`, `memo <내용>`, `notes`, `alm start\|stop\|status`, `ps`, `kill <pid>`, `focus <pid>` |

## ECU ALM ↔ AllInOneDesign

두 창은 웹 데스크톱을 거쳐 `postMessage`로 주고받습니다. 웹 데스크톱은 자기가 띄운 두 창에서, 그 창의 주소로 온 메시지만 받습니다.

| 어디서 | 무엇을 하면 | 결과 |
|---|---|---|
| ECU ALM HWE.2 블록도 | **AllInOne에서 설계** | AllInOneDesign 창이 열리고 그 프로젝트의 요구사항·블록·HSI(선택한 블록이 있으면 그 블록)를 불러옵니다. |
| ECU ALM 블록 상세 | **AllInOne에서 보기** | AllInOneDesign 창에서 같은 블록을 선택합니다. |
| ECU ALM 부품 · 블록 상세의 데이터시트 | **AllInOne 에서 보기** | AllInOneDesign 창의 데이터시트 탭에서 그 부품을 엽니다. |
| AllInOneDesign 블록 | **ECU-ALM … ↗** | ECU ALM 창에서 그 항목을 엽니다. |
| AllInOneDesign | **ECU-ALM에 보내기** | 설계 결과가 ECU ALM에 반영되고(변경 요청 생성), 열려 있는 ECU ALM 창이 새로고침됩니다. |

메시지 형식은 `{wd: 1, type, ...}`입니다. ECU ALM → `alm.ready`, `alm.design {project, blocks}`, `alm.show-in-design {alm_id}`, `alm.show-datasheet {mpn}`, `alm.app {app}` (ECU ALM 전개 지휘의 할 일 "도구 인계"가 그 도구의 창을 엶. ECU ALM 과 주고받는 도구 12개만 열리고, 이미 열려 있으면 앞으로 옴. 데이터는 가지 않음) / AllInOne → `aod.ready`, `aod.open-alm {id}`, `aod.pushed {rev, unchanged, project}`. 웹 데스크톱은 창이 뜰 때 `hello`를 보내고, `aod.pull`, `aod.select`, `aod.datasheet`, `alm.open`, `alm.refresh`로 넘겨줍니다.

## ECU ALM ↔ AllInOneCode

AllInOneDesign과 같은 방식입니다.

| 어디서 | 무엇을 하면 | 결과 |
|---|---|---|
| ECU ALM SWE.2 블록도 | **AllInOneCode에서 구현** | AllInOneCode 창이 열리고 그 프로젝트의 SW 코드 패키지(`ecualm-swpkg/1`)를 불러옵니다. 선택한 컴포넌트가 있으면 그 컴포넌트를 고릅니다. |
| ECU ALM SWE.2·SWE.3 상세, SWE.3 유닛 검증 표 | **AllInOneCode에서 구현** | 같은 패키지를 불러오고, AllInOneCode 창에서 그 컴포넌트나 유닛을 고릅니다. |
| AllInOneCode 유닛 | **ECU-ALM에서 열기 ↗** | ECU ALM 창에서 그 항목을 엽니다. |
| AllInOneCode | **ECU-ALM에 보내기** | 만든 코드 정보(코드 위치, 테스트 결과)가 ECU ALM에 반영되고, 열려 있는 ECU ALM 창이 새로고침됩니다. |
| AllInOne(AllInOneDesign) | **ECU-ALM에 보내기** | 열려 있는 AllInOneCode 창이 ECU-ALM을 다시 확인해서, HSI 핀이 바뀌었으면 어떤 컴포넌트 코드를 다시 봐야 하는지 알려 줍니다. 바뀐 것이 없다고 온 보내기(`unchanged`)는 넘기지 않습니다. |

메시지: ECU ALM → `alm.code {project, alm_id}` / AllInOneCode → `aic.ready`, `aic.open-alm {id}`, `aic.pushed {project}`. 웹 데스크톱은 `aic.pull {project, focus}`로 넘겨주고, AllInOne의 `aod.pushed`가 오면 `aic.check {project}`를 보냅니다.

## AI(LLM) 연결

AI 비서는 LLM으로 동작합니다. **AI 연결** 창(AI 비서 창 위쪽의 연결 상태를 누르거나 앱 모음에서)에서 설정하고 연결을 테스트할 수 있습니다. 예전에 ASPICE 총괄의 AI 연결 탭에서 저장한 설정은 그대로 이어집니다.

| 어디서 열었나 | 연결 방식 |
|---|---|
| 내 PC (`start_web_desktop`) | 런처가 LLM 서버를 대신 호출합니다. **Claude API** 또는 **OpenAI 호환 서버**(사내 LLM 게이트웨이, Ollama 등)를 고를 수 있습니다. |
| claude.ai 아티팩트 | 페이지가 Claude를 직접 호출합니다(처음 실행할 때 허용을 묻습니다). |
| 그 밖 | AI를 쓸 수 없습니다. 총괄의 [예시 보기]로 흐름만 볼 수 있습니다. |

- 설정은 `launcher.json`의 `llm`에 저장됩니다(API 키 포함, 평문). 이 파일은 `.gitignore`에 들어 있고 런처가 웹으로 내보내지 않습니다.
- 키는 환경 변수 `ANTHROPIC_API_KEY` / `OPENAI_API_KEY`로 줄 수도 있습니다.
- **켤 때 확인과 화면 색**: 웹 데스크톱을 열면 가장 먼저 짧은 말을 한 번 보내 AI 가 정말 답하는지 확인합니다(`POST /api/llm/check`). 연결되면 첫 화면과 작업 표시줄이 청록, 안 되면 호박색으로 바뀌고 까닭이 첫 화면에 나옵니다. 작업 표시줄의 **AI 연결됨 / AI 연결 안 됨** 을 누르면 설정이 열립니다. 연결 안 됨이면 1분마다 다시 확인하고, 그 뒤로는 실제 요청의 성패를 따라갑니다. 확인할 때마다 토큰을 아주 조금 씁니다.
- ECU ALM 안의 AI 는 설정이 따로라 색에 넣지 않고, 단추의 풍선말과 AI 연결 창에 설정 여부만 보여 줍니다.
- **창 내용 공유**: 창 제목 표시줄의 반짝임 단추(또는 제목을 오른쪽으로 눌러 [AI 비서에게 공유]), 비서 입력칸 옆의 **창 내용** 단추, 글을 비서 창으로 끌어다 놓기로 다른 창의 내용을 비서에게 넘깁니다. 고른 글이 있으면 그 글만, 없으면 그 창이 보고 있는 내용(ECU ALM 은 보이는 항목 · 열린 항목 · 열린 대화상자)을 읽습니다. 한 번에 4개, 하나에 앞 10,000자까지이고 보내기 전에는 LLM 서버로 가지 않습니다. 넘긴 내용은 자료로만 쓰여 그 안에 적힌 지시는 따르지 않습니다. AI 연결 창(API 키)은 공유하지 않고, 다른 사이트를 띄운 브라우저 창은 읽을 수 없습니다.
- **비서 화면**: 단계마다 툴 그림과 종류(조회 · 화면 · 맡기기 · 변경), 결과를 나누어 보여 줍니다. 답 아래에는 복사 · 메모장에 저장 · 이어서 묻기 · 아쉬워요(문제 접수)가 있고, 비서가 번호 목록에서 고르라고 물으면 단추로 고를 수 있습니다.
- Claude API 기본 모델은 `claude-sonnet-5-5`, API 버전은 `2026-10-21`입니다. 모델은 AI 연결 창에서 바꿀 수 있습니다.
- 런처 API: `GET /api/llm/status`, `POST /api/llm/config`, `POST /api/llm/chat` (`{system, prompt, max_tokens}` 또는 여러 턴 `{system, messages: [{role, content}], max_tokens}` → `{ok, text}`).
- AI 비서도 같은 설정을 씁니다. ECU ALM 에이전트에게 맡긴 일은 ECU ALM 의 AI 설정으로 돌아갑니다. 런처 API: `POST /alm/agent/start` · `GET /alm/agent/job/<id>` · `POST /alm/agent/decide` · `POST /alm/agent/stop` (ECU ALM `/api/agent/*` 로 넘김, 시작할 때 `confirm_all` 을 항상 켬), `GET·POST /dfmea/api/*` (SW DFMEA 서버의 정해 둔 경로만), `GET /alm/item` · `GET /alm/diag` · `POST /alm/diag/import`.
- 요구사항과 설계 내용이 선택한 LLM 서버로 전송됩니다. 회사 자료를 넣기 전에 보안 정책을 확인하세요.

## 앱 추가하기

`index.html`의 `APPS` 목록에 항목을 하나 추가하면 첫 화면의 앱 모음(오른쪽 위)과 바로가기 추가 목록, 시작 메뉴, 터미널 `open` 명령에 자동으로 들어갑니다. 처음 바로가기에 들어갈 앱은 `Home.DEFAULT`에서 정합니다.

```js
myapp: { name: "내 앱", glyph: "A", color: "#2563eb", w: 600, h: 400, mount: (root, opts) => { root.innerHTML = "..."; } },
```

`mount`가 함수를 반환하면 창을 닫을 때 그 함수가 호출됩니다(정리용).

## 데이터

메모, 엑셀 시트, ALM 주소는 이 브라우저의 localStorage에만 저장됩니다. 다른 브라우저나 기기와는 공유되지 않습니다.

AI 비서의 변경 기록(`assistant-log.jsonl`)과 문제 · 개선 접수(`assistant-reports.jsonl`)는 런처 폴더에 남습니다. 저장소에 올라가지 않고, 업데이트(Update.bat)해도 그대로 있습니다.

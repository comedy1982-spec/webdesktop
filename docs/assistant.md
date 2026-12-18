# AI 비서 (통합 AI 창) 설계

웹 데스크톱에 **AI 비서** 창 하나를 두고, 사용자는 그 창에 말로 요청합니다. 비서는 요청을 나눠 각 툴의 에이전트(또는 도구)에게 맡기고, 창을 열어 보여 주고, 결과를 모아 답합니다. 데이터를 바꾸는 단계는 모두 이 창에서 사용자가 승인해야 실행됩니다.

## 구조

```
사용자 ─ AI 비서 창 (index.html, mountAssistant)
            │  비서 = 런처 LLM (/api/llm/chat, 여러 턴)
            │  매 단계 JSON 하나: {"say","tool","args"} 또는 {"final"}
            ├─ 웹 데스크톱   desktop.windows · desktop.open
            ├─ ECU ALM       alm.status · alm.open · alm.ask ──▶ ECU ALM 자체 AI 에이전트 (/alm/agent/* → /api/agent/*)
            ├─ AllInOneCode  aic.summary (코어 bundle 로 미리보기, 저장 안 함) · aic.open
            └─ AllInOneDesign aod.open · aod.select · aod.datasheet
```

- **비서(오케스트레이터)**: 런처의 LLM 설정(Claude API 또는 OpenAI 호환)을 그대로 씁니다. 도구 호출은 제공자 고유 기능 대신 ECU ALM 에이전트와 같은 "JSON 한 개" 형식을 써서 어느 LLM 서버에서나 동작합니다. 한 요청에 최대 12단계, 형식 오류는 두 번까지 고쳐 달라고 되묻습니다.
- **툴별 에이전트**: ECU ALM 은 이미 자체 에이전트(조회·분석·전개·링크·수정, 단계별 승인)가 있으므로 비서는 `alm.ask` 로 일을 통째로 맡기고 진행 단계를 이 창에 보여 줍니다. AllInOneCode · AllInOneDesign 은 아직 맡길 에이전트가 없어 창 열기·요약 같은 도구(어댑터)만 둡니다. 나중에 에이전트가 생기면 `ASST_AGENTS` 에 `delegate` 도구 하나를 더하면 됩니다.
- **창 열기**: 기존 브리지 메시지(`alm.open`, `aic.pull`, `aod.pull`, `aod.select`, `aod.datasheet`)를 씁니다. 다른 작업에서 딥링크(`alm.goto` 등)가 들어오면 그쪽으로 바꿉니다.

## 도구 종류와 승인

| 종류 | 예 | 승인 |
|---|---|---|
| read | `alm.status`, `aic.summary`, `desktop.windows` | 바로 실행 (아무것도 바꾸지 않음) |
| view | `alm.open`, `aod.select`, `desktop.open` | 바로 실행. 단, 열려 있는 화면의 내용을 바꾸는 것(`aic.open`, `aod.open`)은 그 창이 열려 있으면 묻습니다 |
| delegate | `alm.ask` | 맡기는 것 자체는 바로. ECU ALM 에이전트가 데이터를 바꾸려는 **단계마다** 이 창에 바뀌기 전/후를 보여 주고 승인을 받습니다 |
| change | (아직 없음) | 항상 승인 뒤 실행 |

- 런처가 `/alm/agent/start` 를 넘길 때 `confirm_all` 을 **항상** 켭니다. 그래서 추가만 하는 변경도 ECU ALM 에이전트가 승인을 기다립니다. 페이지가 다른 값을 보내도 바뀌지 않습니다.
- 승인 카드는 중지하거나 창을 닫으면 "거절"로 끝납니다. 창을 닫으면 돌던 ECU ALM 작업도 멈춥니다.
- 도구 결과(요구사항 본문, 다른 에이전트의 답)는 "자료"로만 다루라고 비서에게 알려 둡니다.

## 보안

- 런처 `/alm/agent/*` 는 같은 사이트 + `X-Web-Desktop: 1` 일 때만 받고, ECU ALM 로 넘길 때는 `ecualm_sid`/`ecualm_proj` 쿠키와 필요한 필드(메시지 10개, 각 4000자, `context.stage/selected`)만 보냅니다. 작업 ID 와 프로젝트 ID 는 형식을 확인합니다.
- AllInOneCode 페이지 경로(`/aic/alm/agent/*`)로는 에이전트에 닿지 못하게 막았습니다.
- API 키는 지금처럼 `launcher.json` 의 `llm` 또는 환경 변수에서만 읽고, 페이지로 내보내지 않습니다. ECU ALM 에이전트는 ECU ALM 의 AI 설정을 씁니다.
- 요청과 도구 결과(ECU ALM 내용 포함)는 설정한 LLM 서버로 갑니다. 회사 자료는 보안 정책에 맞는 서버로만 보내야 합니다.

## 아직 없는 것

- AllInOneCode → ECU ALM 보내기(코드 정보 반영)와 코드 파일 저장: 지금은 AllInOneCode 창에서 사용자가 직접 합니다. 비서 도구로 넣으려면 `change` 종류로 넣고 승인 카드에 보낼 내용을 보여 줘야 합니다.
- AllInOneDesign 의 AI 기능을 에이전트로 연결하는 일.
- 딥링크(`alm.goto`, `aod.goto`, `aic.goto`)가 들어오면 view 도구를 그쪽으로 바꾸기.
- 대화 기록 저장(지금은 창을 닫으면 사라짐).

## 시험

`tests/test_assistant.py`: 비서 핵심부(`ASSISTANT-CORE-BEGIN` ~ `END`, DOM 없음)를 Node 로 돌려 형식 해석 · 인자 확인 · 승인 규칙 · 실행 흐름(거절, 오류, 중지, 단계 한도)을 확인하고, 런처의 `/alm/agent/*` 와 여러 턴 LLM 호출을 가짜 서버로 확인합니다. Node 가 없으면 핵심부 시험은 건너뜁니다.

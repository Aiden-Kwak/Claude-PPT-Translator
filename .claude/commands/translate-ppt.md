# PPT 번역 스킬

PPT 파일의 레이아웃·서식·표를 모두 보존하면서 자연스러운 번역을 적용한다.
**핵심: unique text 풀만 번역해 토큰을 최소화하고, 매핑 JSON만 수정하면 재번역 없이 빠르게 재적용한다.**

인자: $ARGUMENTS

인자 형식: `<파일명1>[, <파일명2>, ...] [--to=ko|en|ja] [--font=<폰트명>]`
- 파일명: `input/` 폴더 기준, 콤마로 여러 개 가능 (`.PPTX`/`.pptx` 확장자 포함)
- `--to`: 번역 목적 언어 (생략 시 사용자에게 묻기)
- `--font`: 적용할 폰트 (생략 시 사용자에게 묻기)

## 경로 상수 (절대 경로로 사용)

- `ROOT = /Users/aiden-kwak/Desktop/Personal/forWork/pptTranslator`
- `PY = $ROOT/venv/bin/python`
- `extract_ppt.py` — PPT → raw JSON (서식·표·그룹·노트 포함)
- `extract_context.py` — raw JSON → 슬라이드별 줄글 컨텍스트 (문맥 파악용, 번역 직전 1회 읽기)
- `extract_texts.py` — raw JSON → unique text 풀 (NBSP/ZWSP 정규화 포함)
- `chunk_texts.py` — texts.json → N개 청크 파일 (병렬 번역용 슬라이스 분할)
- `reconcile_translations.py` — 1개 이상의 에이전트 출력을 (id, text) 기준 정합화 + 깨진 JSON 자동 복구
- `apply_text_map.py` — 번역 매핑 → translated JSON (NBSP 정규화 매칭, 표·노트 포함)
- `apply_translation.py` — translated JSON + 원본 PPT → 최종 PPT (그룹 재귀, 노트, autofit 처리)

## 워크플로우 (단일 파일 기준; 여러 파일이면 각각 반복)

### 1. 인자 파싱
- `$ARGUMENTS`에서 파일명·옵션 추출
- 파일이 없으면 `input/` 내용을 보여주고 AskUserQuestion으로 선택

### 2. 부족한 옵션만 묻기 (AskUserQuestion, 1회로 통합)
인자에 없을 때만 묻는다. 한 번의 호출에 필요한 질문만 묶기.

**번역 방향 (옵션이 더 필요하면 추가):**
- 영어 → 한국어 (대부분의 경우 기본)
- 한국어 → 영어
- 일본어 → 한국어

**폰트 옵션 (한국어 결과물용으로 자주 쓰이는 것들 포함):**
- 변경 안 함 (원본 유지)
- 맑은 고딕
- Pretendard
- IBM Plex Sans KR
- (Other에서 직접 입력 가능)

### 3. venv 점검 (조용히)
```bash
$PY -c "import pptx" || python3 -m venv $ROOT/venv && $ROOT/venv/bin/pip install python-pptx
```

### 4. PPT → raw JSON → context + unique texts (한 Bash 호출로 묶기)
```bash
$PY $ROOT/scripts/extract_ppt.py "input/<파일>.pptx" > /tmp/<slug>_raw.json
$PY $ROOT/scripts/extract_context.py /tmp/<slug>_raw.json > /tmp/<slug>_context.txt
$PY $ROOT/scripts/extract_texts.py /tmp/<slug>_raw.json > /tmp/<slug>_texts.json
```
- `<slug>`은 파일명에서 안전 문자만 추린 짧은 식별자
- `_context.txt`는 슬라이드별 줄글 — 전체 흐름·논리·톤 파악용
- `_texts.json`은 unique 번역 대상만 추린 풀 (표 포함, 숫자·기호 자동 제외)

### 5. **문맥 파악 (필수, 번역 전 반드시 1회)**
Read 도구로 `/tmp/<slug>_context.txt`를 끝까지 읽는다.
- 슬라이드별 메시지·논리 흐름·자료의 목적(영업, 기술, 교육 등)을 머릿속에 그린다
- 반복되는 핵심 키워드, 슬로건, 강조 표현을 인지한다 (예: "shift left", "Mythos effect")
- 톤(격식/캐주얼, 마케팅/기술)을 결정한다
- 같은 영어 단어가 슬라이드 위치에 따라 다르게 번역되어야 할지 (예: 제목 vs 본문) 미리 정한다
- 인접 run이 단어/문장 중간에서 끊긴 경우를 확인 (run 단위로 따로 번역하면 어색해짐 — 합쳐서 의미 단위로 분배할 필요)

### 6. unique texts 읽기
- Read 도구로 `/tmp/<slug>_texts.json`만 본다. 보통 100~400개 텍스트로 압축되어 raw 대비 10배 이상 효율적
- raw JSON은 절대 Read하지 말 것 — 5단계의 context로 충분

### 7. 번역 매핑 JSON 작성 — **병렬 Haiku 서브에이전트가 기본 경로**

번역은 단순 변환 작업이므로 가벼운 Haiku 모델에 위임. 텍스트가 많으면 N개 청크로 쪼개 동시 발사해 wall clock을 거의 N배 단축한다.

#### 청크 수 휴리스틱

| unique texts 개수 | 청크 수 (N) | 비고 |
|---|---|---|
| < 100 | 1 (분할 안 함) | 메인이 직접 매핑 작성도 가능 |
| 100 – 250 | 2 | |
| 250 – 500 | 3 | |
| 500 – 1000 | 4 | |
| > 1000 | 5 | 더 늘려도 컨텍스트 토큰만 늘고 효과는 체감 둔화 |

너무 많이 쪼개면 각 에이전트가 같은 `context.txt`를 중복으로 읽어 입력 토큰이 손해다. 5개 정도가 상한.

#### 7-a. 청크 분할
```bash
$PY $ROOT/scripts/chunk_texts.py /tmp/<slug>_texts.json /tmp/<slug>_chunks N
```
출력: `/tmp/<slug>_chunks/chunk_0.json`, `chunk_1.json`, … (연속 슬라이스, id·text 보존)

#### 7-b. Haiku 에이전트 N개 **병렬 발사** (한 메시지에 모두)
N개 `Agent` 호출을 **단일 메시지에 함께** 보낸다. 각 호출에 `run_in_background=true`. 메인은 그 사이 idle, 모두 완료되면 자동 알림.

```
Agent(
  subagent_type="general-purpose",
  model="haiku",
  description="PPT 번역 (<slug> chunk i)",
  prompt=<번역 프롬프트, 아래 템플릿>,
  run_in_background=true
)
```

번역 프롬프트 템플릿:
```
너는 PPT 번역 전담 에이전트다. 영어 → 한국어로 번역한다. 이 작업은 N분할 병렬 처리 중 i번째 청크다.

## 입력
- 컨텍스트(전체 문서 흐름): /tmp/<slug>_context.txt  ← 먼저 Read
- 내가 번역할 청크: /tmp/<slug>_chunks/chunk_i.json  ← {id, text} 배열

## 출력 (Write)
- /tmp/<slug>_chunks/agent_i.json
- 형식: [{"id": N, "text": "<원문 그대로>", "translated_text": "<번역>"}, ...]
- **내 청크의 모든 항목**을 한 번씩만, id·text 원본과 완전 동일

## 절차
1. context.txt 처음부터 끝까지 Read해 자료 목적·논리·톤·반복 키워드 파악
2. chunk_i.json Read
3. 각 항목 번역 후 출력 파일 Write

## 번역 규칙
- 자연스러운 한국어. 번역체 금지, 영어 어순 그대로 옮기지 말 것
- 능동형 우선, "당신의" 같은 2인칭 가급적 생략
- "~을 위해/~에 대한/~을 통해" 남용 금지
- 한국어가 영어보다 길어지지 않게 간결하게
- 고유명사·제품명·URL·CVE 번호·숫자 원문 유지
- 줄바꿈(\n)·앞뒤 공백 보존
- run이 단어 중간에서 끊긴 경우 인접 run과 의미 단위로 분배
- 같은 원문은 같은 번역으로 통일
- 본문은 격식체(~합니다/~입니다), [NOTES]는 약간 자연스러운 발표 톤
- **텍스트 내부 큰따옴표는 반드시 \\\" 로 escape** (JSON 깨짐 방지)

## 검증
- 항목 수가 입력 chunk_i.json과 동일
- 빈 translated_text 없음
- 완료 후 항목 수와 출력 경로만 짧게 보고 (번역문 내용은 절대 출력 금지 — 토큰 낭비)
```

#### 7-c. 청크 결과 정합화 (가변 인자)
모든 에이전트 완료 후, 청크 출력 파일들을 한꺼번에 reconcile:
```bash
$PY $ROOT/scripts/reconcile_translations.py /tmp/<slug>_texts.json \
    /tmp/<slug>_chunks/agent_0.json /tmp/<slug>_chunks/agent_1.json ... \
    /tmp/<slug>_translations.json
```
- 원본 (id, text)가 진실 소스 — 에이전트가 text를 변형해도 무시
- 깨진 JSON은 자동 라인 단위 복구
- `fallback` 카운트가 청크 항목 수와 비슷하다면 그 에이전트가 통째로 실패한 것 — 해당 청크만 재발사

**N=1 경로 (텍스트가 적을 때)**: 청크 분할 생략. `extract_texts.py`로 만든 `texts.json`을 곧장 단일 Haiku 에이전트(`agent.json` 출력)에 넘기고 `reconcile`에 1개 파일만 전달.

**메인이 직접 쓰는 경로**: 텍스트가 50개 미만이거나 톤이 매우 까다롭다면 메인이 Write로 매핑 JSON 작성. 형식은 동일.

### 7-2. 번역 규칙 (서브에이전트·메인 둘 다 동일하게 지킬 것)

- **자연스러운 한국어가 기본.** 번역체·직역체 금지. 영어 어순 그대로 옮기지 말 것
- 능동형 우선. "~에 의해 X됩니다" → "X합니다"
- "당신의/귀하의" 같은 2인칭 가급적 생략
- "~을 위해", "~에 대한", "~을 통해" 남용 금지
- **간결성 최우선**: 영→한 번역은 길어지기 쉬워 도형 박스를 벗어난다. `apply_translation.py`가 `auto_size = TEXT_TO_FIT_SHAPE`로 자동 축소를 걸지만, 너무 길면 폰트가 비정상적으로 작아지므로 번역 단계에서 짧게 다듬는 것이 최우선
- 기술 용어·고유명사·제품명·URL·CVE 번호·숫자는 원문 유지
- 줄바꿈(`\n`)·앞뒤 공백은 원문과 동일하게 보존 (apply 단계에서 서식이 깨질 수 있음)
- run이 단어 중간에서 끊긴 경우(예: "ri" + "sk management") 두 run 합쳐서 의미 단위로 자연스럽게 분배
- 같은 원문은 같은 번역으로 통일 (unique 풀 구조라 자동 보장)
- 마케팅·세일즈 자료는 격식체(~합니다, ~입니다). [NOTES]는 약간 자연스러운 발표 톤
- **슬라이드 컨텍스트를 항상 의식할 것** — 각 텍스트는 슬라이드의 흐름·역할 안에서 의미를 갖는다. 한 줄만 떼어 직역하면 슬라이드 메시지가 어긋난다
- **슬라이드 노트도 번역 대상**이다. context.txt와 texts.json에 노트가 포함된다

### 8. 매핑 적용 → PPT 생성
```bash
$PY $ROOT/scripts/apply_text_map.py /tmp/<slug>_raw.json /tmp/<slug>_translations.json /tmp/<slug>_translated.json
$PY $ROOT/scripts/apply_translation.py "input/<파일>.pptx" /tmp/<slug>_translated.json "output/<파일명>_translated.pptx" "<폰트명>"
```
폰트를 변경하지 않으면 마지막 인자 생략.

### 9. 결과 보고 + 정리
- 출력 파일 경로 안내
- 슬라이드 수, 번역된 unique 텍스트 수
- `/tmp/<slug>_*` 임시파일 삭제 (단, 사용자의 추가 수정 가능성이 있으면 `_translations.json`은 잠시 보존)

## 재적용 워크플로우 (사용자가 톤·표현 수정 요청 시)

전체를 다시 번역하지 말 것:
1. `/tmp/<slug>_translations.json`을 Edit (특정 항목만 수정)
2. 필요하면 `_context.txt`를 다시 훑어 톤·맥락 재확인
3. `apply_text_map.py` → `apply_translation.py` 재실행
4. 출력 PPT 덮어쓰기

특정 청크만 품질이 낮다면 해당 `agent_i.json`만 지우고 그 청크에 대해서만 Agent 재발사 → `reconcile_translations.py`에 여전히 모든 청크 파일을 넘기면 자동 합산.

## 여러 파일 처리

파일 단위도 병렬: 각 파일의 extract 단계는 한 Bash 호출에 묶고, 번역 에이전트 N개씩을 **모든 파일 분량 합쳐 한 메시지에** 발사해서 wall clock을 더 줄인다. 슬러그는 파일별로 다르게 잡아 충돌 방지.

## 성능 노트

- **최대 병목**: Haiku 에이전트의 직렬 추론 (N개 텍스트 ≈ 2~3분 wall clock). 청크 병렬화로 거의 선형 단축
- **메인 idle 시간 활용 금지**: 에이전트 발사 후 폴링·sleep 절대 금지. 완료 알림이 자동으로 들어온다
- **단일 메시지 다중 발사 필수**: 청크 N개를 N개의 Agent 호출로 보내되 **한 메시지 안에** 묶어야 진짜 병렬. 메시지를 나눠 보내면 직렬화되어 효과 사라짐
- **여러 PPT 파일은 항상 병렬**: 파일 단위로도 동시 발사

## 흔한 함정 (실제로 겪었음)

- ❌ raw JSON을 Read로 보기 → 토큰 낭비. context.txt + texts.json 조합으로 충분
- ❌ texts만 보고 한 줄씩 직역 → 슬라이드 메시지와 맞지 않는 번역. 컨텍스트 파악 필수
- ❌ run 단위에 너무 충실해 번역체가 됨 → 인접 run을 의미 단위로 합쳐서 자연스럽게
- ❌ "(직접 입력)"으로 매번 IBM Plex Sans KR 입력 → 폰트 옵션에 미리 포함
- ❌ 표·그룹·노트 누락 → 헬퍼들은 이미 처리하지만, 새 스크립트 추가 시 동기화 잊지 말 것
- ❌ **한국어 길이로 도형 오버플로** → autofit 처리되어도 한계가 있음. 번역에서 간결성 필수
- ❌ **서브에이전트가 text를 변형하거나 항목을 추가/누락** → 반드시 `reconcile_translations.py`로 id 기준 정합화. 이걸 건너뛰면 매핑 적용 시 KeyError 또는 누락 발생
- ❌ **서브에이전트가 텍스트 내부 큰따옴표를 escape하지 않아 JSON이 깨짐** → `reconcile_translations.py`가 자동으로 라인 단위 복구. 직접 sed로 손대지 말 것
- ❌ **NBSP / 제로폭 공백 매칭 실패** → IBM 자료처럼 단어 사이에 `\xa0`(NBSP)나 `​`(ZWSP)가 끼면 매핑 키와 raw 키가 달라져 매칭 실패하고 영어로 남는다. `extract_texts.py`/`apply_text_map.py`가 `normalize()`로 처리. apply 출력의 `misses` 값이 크면 정규화 누락 의심
- ❌ 메인 컨텍스트에서 직접 번역 → 텍스트가 많으면(>100) 토큰 폭주. Haiku 서브에이전트 사용이 기본
- ❌ **청크 에이전트를 메시지 단위로 직렬 발사** → 병렬 효과 사라진다. N개 Agent 호출은 반드시 한 메시지에 묶을 것 (`run_in_background=true`)
- ❌ **에이전트 한 개에 너무 많은 텍스트(>500)** → Haiku도 출력 토큰이 커지면 wall clock이 비선형으로 증가하고 JSON 깨질 확률 상승. 청크 휴리스틱 표 준수

## 폴더 구조
- `input/` — 원본 PPT
- `output/` — 번역된 PPT (`<원본명>_translated.pptx`)
- `scripts/` — 7개 헬퍼 스크립트
- `venv/` — python-pptx 설치된 환경

## 파이프라인 한눈에 보기

```mermaid
flowchart TD
    PPT["입력 PPT (input/*.pptx)"] -->|extract_ppt.py| RAW["raw.json<br/>서식·표·그룹·노트"]
    RAW -->|extract_context.py| CTX["context.txt<br/>슬라이드별 줄글"]
    RAW -->|extract_texts.py| TEXTS["texts.json<br/>NBSP/ZWSP 정규화된 unique 풀"]
    TEXTS -->|chunk_texts.py N| CHUNKS["chunks/chunk_0.json … chunk_{N-1}.json"]

    CHUNKS --> A0["Haiku Agent #0<br/>(run_in_background)"]
    CHUNKS --> A1["Haiku Agent #1<br/>(run_in_background)"]
    CHUNKS --> AN["Haiku Agent #N-1<br/>(run_in_background)"]
    CTX -. 공유 컨텍스트 .-> A0
    CTX -. 공유 컨텍스트 .-> A1
    CTX -. 공유 컨텍스트 .-> AN

    A0 --> OUTS["chunks/agent_0.json …<br/>agent_{N-1}.json"]
    A1 --> OUTS
    AN --> OUTS

    OUTS -->|"reconcile_translations.py<br/>(가변 인자, JSON 자동 복구)"| TRANS["translations.json"]
    TEXTS -. 진실 소스 (id, text) .-> TRANS
    TRANS -->|"apply_text_map.py<br/>(NBSP 정규화 매칭)"| TRMAP["translated.json"]
    RAW --> TRMAP
    TRMAP -->|"apply_translation.py<br/>(그룹 재귀 + autofit + 폰트)"| OUT["출력 PPT<br/>(output/*_translated.pptx)"]

    classDef agent fill:#fde68a,stroke:#92400e,color:#000
    classDef artifact fill:#dbeafe,stroke:#1d4ed8,color:#000
    classDef output fill:#bbf7d0,stroke:#166534,color:#000
    class A0,A1,AN agent
    class RAW,CTX,TEXTS,CHUNKS,OUTS,TRANS,TRMAP artifact
    class PPT,OUT output
```

읽는 법:
- 굵은 화살표는 데이터 흐름, 점선은 보조/공유 입력
- 노란 노드는 병렬로 동시 실행되는 Haiku 서브에이전트
- `chunks/agent_*.json` 묶음은 `reconcile`이 가변 인자로 모두 받아 합치고, 동시에 `texts.json`이 `(id, text)`의 진실 소스로 들어가 에이전트가 변형한 원문을 덮어쓴다
- `translated.json`은 `raw.json`의 구조(슬라이드/도형/문단/run)에 `translated_text`만 끼워 넣은 형태라 `apply_translation.py`에서 위치 키로 정확히 다시 박힌다

## 처리 범위 요약 (지금 버전)

| 대상 | 처리 |
|---|---|
| 일반 텍스트 프레임 | ✅ |
| 표(Table) 셀 | ✅ |
| 그룹 도형(GROUP) 내부 텍스트 (재귀) | ✅ |
| 슬라이드 노트 | ✅ |
| 도형 오버플로 (한국어 길이 증가) | ✅ `TEXT_TO_FIT_SHAPE` 자동 적용 |
| 차트(Chart) 내부 텍스트 | ⚠️ 미지원 (필요 시 추후 추가) |
| 마스터 슬라이드/레이아웃의 고정 텍스트 | ⚠️ 미지원 |

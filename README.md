# PPT Translator

PPT 파일의 레이아웃·서식·표·그룹 도형·슬라이드 노트를 모두 보존한 채로 번역하고, 원하는 폰트로 일괄 변경하는 Claude Code 스킬.

**핵심 특징**
- ✅ **자연스러운 한국어** — 번역체·직역체 금지 규칙을 스킬에 박아 두고, 메인이 슬라이드 흐름을 먼저 파악한 뒤 번역 위임
- ✅ **병렬 처리** — 텍스트 풀을 N개 청크로 쪼개 Haiku 서브에이전트를 동시 발사. 단일 처리 대비 약 **2× 빠름**
- ✅ **NBSP/ZWSP 안전** — IBM 자료처럼 단어 사이에 non-breaking space가 끼어 있어도 매칭 실패 없음
- ✅ **그룹 도형·슬라이드 노트까지** — 재귀 탐색으로 누락 제거
- ✅ **오버플로 자동 보정** — `auto_size = TEXT_TO_FIT_SHAPE`로 한국어 늘어남에 자동 적응

---

## 빠른 시작

### 1. 셋업 (1회)

```bash
cd /Users/aiden-kwak/Desktop/Personal/forWork/pptTranslator
python3 -m venv venv
source venv/bin/activate
pip install python-pptx
```

### 2. 파일 배치

```
input/<파일명>.pptx     ← 번역할 원본을 여기에
output/                 ← 번역 결과가 자동 저장됨
```

### 3. Claude Code에서 실행

```
/translate-ppt <파일명>.pptx
```

콤마로 여러 파일을 한 번에 처리할 수도 있고, 옵션도 줄 수 있다:

```
/translate-ppt foo.pptx, bar.pptx --to=ko --font="IBM Plex Sans KR"
```

- `--to` 생략 시 사용자에게 번역 방향을 묻는다 (영→한이 기본)
- `--font` 생략 시 폰트 옵션을 묻는다 (맑은 고딕 / Pretendard / IBM Plex Sans KR / Arial / 변경 안 함)

출력: `output/<원본명>_translated.pptx`

---

## 파이프라인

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

**핵심 설계 원칙**
1. raw JSON은 메인이 절대 읽지 않는다 (토큰 폭증 방지). 메인은 `context.txt`만 읽고 흐름을 파악
2. 번역은 가벼운 Haiku 서브에이전트에 위임 (메인 컨텍스트 절약)
3. 큰 PPT는 청크로 쪼개 Haiku를 **단일 메시지 안에서** 병렬 발사 (직렬화 방지)
4. 에이전트 결과는 신뢰 X — `texts.json`의 `(id, text)`를 진실 소스 삼아 `reconcile`로 정합화
5. NBSP·ZWSP·escape되지 않은 따옴표 등 PPT/LLM 특유 함정은 모두 헬퍼가 자동 처리

---

## 실행 시간 (실측)

IBM Concert Protect 자료 두 개로 측정. 5청크 (cf 2 + en 3) 병렬 발사.

| 단계 | 시간 |
|---|---|
| extract + chunk (양 PPT) | **1s** |
| Haiku 5개 청크 병렬 추론 (wall clock = 가장 느린 청크) | **77s** |
| reconcile + apply_text_map + apply_translation (양 PPT) | **~3s** |
| **번역 시작 → 완료 총 wall clock** | **137s** |

청크별 duration:
- cf (238 texts, 2분할): 71s / 77s
- en (428 texts, 3분할): 56s / 66s / 49s

### 단일 vs 병렬

| 비교 축 | 단일 에이전트 | 청크 병렬 | 단축 |
|---|---|---|---|
| Client deck 번역 | 142s | max 77s | **1.84×** |
| Enablement 번역 | 156s | max 66s | **2.36×** |
| 두 파일 합산 wall clock | ~156s | **77s** | **2.0×** |

총 137s 중 추론은 77s, 나머지는 메인-에이전트 메시지 라운드트립 오버헤드. 청크 수를 늘려도 이 오버헤드는 줄지 않으므로 작은 PPT에서는 효과가 둔화한다.

### 청크 수 휴리스틱

| unique texts 개수 | 청크 수 N |
|---|---|
| < 100 | 1 (분할 안 함) |
| 100 – 250 | 2 |
| 250 – 500 | 3 |
| 500 – 1000 | 4 |
| > 1000 | 5 (상한, 더 늘려도 효과 둔화) |

---

## 폴더 구조

```
pptTranslator/
├── input/                          # 번역할 원본 PPT
├── output/                         # <원본명>_translated.pptx 자동 저장
├── scripts/                        # 7개 헬퍼 (아래 표 참조)
├── venv/                           # python-pptx 설치 환경
├── .claude/commands/translate-ppt.md   # 스킬 정의
├── CLAUDE.md                       # 프로젝트 안내
└── README.md                       # 이 파일
```

### 헬퍼 스크립트

| 스크립트 | 입력 | 출력 | 역할 |
|---|---|---|---|
| `extract_ppt.py` | `.pptx` | `raw.json` | 서식 메타데이터 + 표·그룹 재귀·슬라이드 노트 모두 추출 |
| `extract_context.py` | `raw.json` | `context.txt` | 슬라이드별 줄글 컨텍스트 (메인·서브에이전트 1회 Read용) |
| `extract_texts.py` | `raw.json` | `texts.json` | unique 번역 대상 텍스트 풀 (NBSP/ZWSP 정규화) |
| `chunk_texts.py` | `texts.json` | `chunks/chunk_*.json` | N개 연속 슬라이스 청크 분할 (병렬 번역용) |
| `reconcile_translations.py` | `texts.json` + agent 출력 1+개 | `translations.json` | id 기준 정합화 + 깨진 JSON 자동 복구 |
| `apply_text_map.py` | `raw.json` + `translations.json` | `translated.json` | raw 구조에 `translated_text` 부여 (정규화 매칭) |
| `apply_translation.py` | 원본 `.pptx` + `translated.json` | 출력 `.pptx` | 그룹 재귀 + autofit + 폰트 변경 |

---

## 번역 톤 규칙 (스킬에 박혀 있음)

서브에이전트와 메인 모두 동일 규칙:

- 자연스러운 한국어. 번역체 절대 금지, 영어 어순 그대로 옮기지 말 것
- 능동형 우선. "X에 의해 Y됩니다" → "X합니다"
- "당신의/귀하의" 같은 2인칭 가급적 생략
- "~을 위해", "~에 대한", "~을 통해" 남용 금지
- **간결성 최우선** — 영→한은 길어지기 쉬워 도형 박스를 벗어남
- 기술 용어·고유명사·제품명·URL·CVE 번호·숫자 원문 유지
- 줄바꿈(`\n`)·앞뒤 공백 보존
- run이 단어 중간에서 끊겼다면(예: "ri"+"sk management") 인접 run과 의미 단위로 분할 번역
- 같은 원문은 같은 번역으로 통일 (unique 풀 구조로 자동 보장)
- 본문은 마케팅 격식체(~합니다/~입니다), `[NOTES]`는 약간 자연스러운 발표 톤
- **슬라이드 노트도 번역 대상**

---

## 재적용 (사용자가 톤 수정 요청 시)

전체를 다시 번역하지 말 것:

```bash
# 1. translations.json 직접 편집 (특정 항목만 수정)
# 2. apply 단계만 다시 실행
venv/bin/python scripts/apply_text_map.py /tmp/<slug>_raw.json /tmp/<slug>_translations.json /tmp/<slug>_translated.json
venv/bin/python scripts/apply_translation.py "input/<파일>.pptx" /tmp/<slug>_translated.json "output/<파일>_translated.pptx" "IBM Plex Sans KR"
```

특정 청크만 품질이 낮다면 해당 `agent_i.json`만 지우고 그 청크에 대해서만 Agent 재발사 → `reconcile`에 청크 결과 전체를 다시 넘기면 자동 합산.

---

## 흔한 함정 (실제로 겪었음)

- ❌ raw JSON을 직접 읽기 → 토큰 폭증. `context.txt` + `texts.json` 조합으로 충분
- ❌ unique texts만 보고 한 줄씩 직역 → 슬라이드 메시지와 어긋남. 반드시 `context.txt` 먼저 읽기
- ❌ run 단위에 너무 충실해 번역체가 됨 → 인접 run을 의미 단위로 합쳐서 자연스럽게
- ❌ 청크 에이전트를 메시지 단위로 직렬 발사 → 병렬 효과 사라짐. 반드시 **한 메시지**에 묶고 `run_in_background=true`
- ❌ 한 에이전트에 500개 넘는 텍스트 → wall clock 비선형 증가, JSON 깨질 확률↑. 청크 휴리스틱 표 준수
- ❌ NBSP / 제로폭 공백 매칭 실패 → IBM 자료처럼 `\xa0`이 끼면 매핑 키와 raw 키가 달라짐. `normalize()` 누락 시 영문 그대로 남음
- ❌ 서브에이전트가 텍스트 내부 따옴표를 escape 안 함 → `reconcile`이 자동 라인 단위 복구
- ❌ 한국어 길이로 도형 오버플로 → autofit 자동 적용되지만 너무 길면 폰트가 작아짐. 번역 단계에서 간결성 필수

---

## 처리 범위

| 대상 | 지원 |
|---|---|
| 일반 텍스트 프레임 | ✅ |
| 표(Table) 셀 | ✅ |
| 그룹 도형(GROUP) 내부 텍스트 (재귀) | ✅ |
| 슬라이드 노트 | ✅ |
| 도형 오버플로 자동 보정 | ✅ (`TEXT_TO_FIT_SHAPE`) |
| 차트(Chart) 내부 텍스트 | ⚠️ 미지원 (필요 시 추가) |
| 마스터 슬라이드/레이아웃 고정 텍스트 | ⚠️ 미지원 |

---

## 의존성

- Python 3
- [python-pptx](https://python-pptx.readthedocs.io/) 1.0.x
- Claude Code (스킬·서브에이전트 호출용)

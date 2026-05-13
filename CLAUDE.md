# PPT Translator

PPT 파일의 원본 서식을 유지하면서 AI 번역 및 폰트 변경을 수행하는 Claude Code 스킬.

## 사용법

```
/translate-ppt <파일명.pptx>
```

## 폴더 구조

- `input/` - 번역할 원본 PPT 파일
- `output/` - 번역된 PPT 파일 (자동 생성)
- `scripts/extract_ppt.py` - PPT → raw JSON (서식·표·그룹·노트 포함)
- `scripts/extract_context.py` - raw JSON → 슬라이드별 줄글 컨텍스트 (번역 전 문맥 파악용)
- `scripts/extract_texts.py` - raw JSON → unique 번역 대상 텍스트 풀 (NBSP/ZWSP 정규화)
- `scripts/chunk_texts.py` - texts.json을 N개 청크로 분할 (병렬 번역용)
- `scripts/reconcile_translations.py` - 1개 이상 에이전트 출력을 id 기준 정합화 + 깨진 JSON 자동 복구
- `scripts/apply_text_map.py` - 번역 매핑 → translated JSON (표·노트 포함)
- `scripts/apply_translation.py` - translated JSON + 원본 PPT → 최종 PPT (그룹 재귀·노트·autofit·폰트 변경)
- `.claude/commands/translate-ppt.md` - 번역 스킬 정의 (Haiku 서브에이전트 위임·번역 톤 규칙)

## 의존성

- Python 3
- python-pptx (venv에 설치됨: `venv/bin/python`)
- venv 재설치: `python3 -m venv venv && source venv/bin/activate && pip install python-pptx`

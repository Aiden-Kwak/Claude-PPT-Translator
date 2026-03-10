# PPT Translator

PPT 파일의 원본 서식을 유지하면서 AI 번역 및 폰트 변경을 수행하는 Claude Code 스킬.

## 사용법

```
/translate-ppt <파일명.pptx>
```

## 폴더 구조

- `input/` - 번역할 원본 PPT 파일
- `output/` - 번역된 PPT 파일 (자동 생성)
- `scripts/extract_ppt.py` - PPT에서 텍스트+서식 메타데이터를 JSON으로 추출 (표 포함)
- `scripts/apply_translation.py` - 번역 결과를 원본 PPT에 적용 (서식 유지, 폰트 변경, 표 포함)
- `.claude/commands/translate-ppt.md` - 번역 스킬 정의

## 의존성

- Python 3
- python-pptx (venv에 설치됨: `venv/bin/python`)
- venv 재설치: `python3 -m venv venv && source venv/bin/activate && pip install python-pptx`

#!/usr/bin/env python3
"""Reconcile one or more translator-agent outputs against the source texts file.

Robust against three common subagent failures:
  (1) text 필드를 변형하거나 항목 추가/누락 → 원본 (id, text) 진실 소스 사용
  (2) 텍스트 안 큰따옴표를 escape 안 해 JSON 깨짐 → 라인 단위 복구
  (3) 청크 병렬 처리 → 여러 agent 출력 파일을 합쳐서 처리

Usage: reconcile_translations.py <texts.json> <agent1.json> [agent2.json ...] <out.json>
마지막 인자는 항상 출력 경로, 그 사이는 1개 이상의 에이전트 출력.
"""
import json
import re
import sys


def load_with_repair(path):
    raw = open(path, "r", encoding="utf-8").read()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    fixed_lines = []
    pat = re.compile(r'^(\s*"(?:text|translated_text)":\s*")(.*)(",?)\s*$')
    for line in raw.split("\n"):
        m = pat.match(line)
        if m:
            prefix, val, suffix = m.groups()
            val = val.replace('\\"', "\x00").replace('"', '\\"').replace("\x00", '\\"')
            line = prefix + val + suffix
        fixed_lines.append(line)
    return json.loads("\n".join(fixed_lines))


def main():
    if len(sys.argv) < 4:
        print("Usage: reconcile_translations.py <texts.json> <agent1.json> [agent2.json ...] <out.json>", file=sys.stderr)
        sys.exit(1)

    src_path = sys.argv[1]
    out_path = sys.argv[-1]
    agent_paths = sys.argv[2:-1]

    src = json.load(open(src_path, "r", encoding="utf-8"))

    by_id = {}
    for p in agent_paths:
        agent = load_with_repair(p)
        for x in agent:
            if isinstance(x, dict) and "id" in x and x.get("translated_text"):
                by_id[x["id"]] = x

    reconciled = []
    fallback = 0
    for item in src:
        tid = item["id"]
        text = item["text"]
        cand = by_id.get(tid, {})
        translated = cand.get("translated_text") or text
        if cand.get("translated_text") is None:
            fallback += 1
        reconciled.append({"id": tid, "text": text, "translated_text": translated})

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(reconciled, f, ensure_ascii=False, indent=2)

    print(f"reconciled: {len(reconciled)} items from {len(agent_paths)} agent file(s), fallback: {fallback}")


if __name__ == "__main__":
    main()

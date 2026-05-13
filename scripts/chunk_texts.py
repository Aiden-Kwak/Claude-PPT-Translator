#!/usr/bin/env python3
"""Split a unique-text pool into N chunks for parallel translation agents.

Slicing strategy: 연속 슬라이스(첫 1/N, 두번째 1/N, ...). 같은 슬라이드의
인접 텍스트가 한 에이전트에 모이도록 해서 톤·용어 일관성을 높인다.
각 청크는 원본 (id, text)를 그대로 보존한다.

Usage: chunk_texts.py <texts.json> <out_dir> <n_chunks>
"""
import json
import os
import sys


def main():
    src = sys.argv[1]
    out_dir = sys.argv[2]
    n = int(sys.argv[3])

    os.makedirs(out_dir, exist_ok=True)
    texts = json.load(open(src, "r", encoding="utf-8"))
    total = len(texts)
    if n < 1:
        n = 1
    n = min(n, total) if total else 1

    base, rem = divmod(total, n)
    chunks = []
    start = 0
    for i in range(n):
        size = base + (1 if i < rem else 0)
        chunks.append(texts[start:start + size])
        start += size

    for i, chunk in enumerate(chunks):
        path = os.path.join(out_dir, f"chunk_{i}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(chunk, f, ensure_ascii=False, indent=2)
        print(f"  {path}: {len(chunk)} items")
    print(f"split {total} items into {n} chunks at {out_dir}")


if __name__ == "__main__":
    main()

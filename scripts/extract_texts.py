#!/usr/bin/env python3
"""Extract unique non-trivial text strings from an extracted PPT JSON.
Covers text_frame, table, and slide notes.

Normalizes non-ASCII whitespace so that matching survives human/LLM rewrites
that silently convert NBSP / zero-width space into plain ASCII space.
"""
import json
import sys
import re


def normalize(text: str) -> str:
    """비ASCII 공백·제로폭 문자를 일반 공백/제거로 정규화. apply 단계와 짝을 맞춰야 한다."""
    if text is None:
        return ""
    t = text.replace("​", "")  # zero-width space 제거
    t = t.replace("‌", "").replace("‍", "")  # ZWNJ, ZWJ
    t = t.replace("﻿", "")  # BOM
    t = t.replace("\xa0", " ")  # non-breaking space → 일반 공백
    return t


def needs_translation(text: str) -> bool:
    if not text:
        return False
    stripped = text.strip()
    if not stripped:
        return False
    if not re.search(r"[A-Za-z]", stripped):
        return False
    return True


def iter_runs(slide):
    for shape in slide.get("shapes", []):
        if shape.get("shape_type") == "table":
            for row in shape.get("rows", []):
                for cell in row.get("cells", []):
                    for para in cell.get("paragraphs", []):
                        for run in para.get("runs", []):
                            yield run
        else:
            for para in shape.get("paragraphs", []):
                for run in para.get("runs", []):
                    yield run
    notes = slide.get("notes")
    if notes:
        for para in notes.get("paragraphs", []):
            for run in para.get("runs", []):
                yield run


def main():
    src = sys.argv[1]
    with open(src, "r", encoding="utf-8") as f:
        data = json.load(f)

    seen = {}
    order = []
    for slide in data:
        for run in iter_runs(slide):
            text = normalize(run.get("text", ""))
            if needs_translation(text) and text not in seen:
                seen[text] = len(order)
                order.append(text)

    out = [{"id": i, "text": t} for i, t in enumerate(order)]
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()

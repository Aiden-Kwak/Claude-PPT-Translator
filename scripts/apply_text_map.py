#!/usr/bin/env python3
"""Apply a translation mapping back to an extracted PPT JSON.
Adds 'translated_text' field to every run (text frames, tables, and slide notes).

Matching is done on a normalized form of the text so that PPT-side NBSP /
zero-width space / non-ASCII whitespace doesn't break lookups against mapping
files written with plain ASCII spaces.
"""
import json
import sys


def normalize(text: str) -> str:
    if text is None:
        return ""
    t = text.replace("​", "")
    t = t.replace("‌", "").replace("‍", "")
    t = t.replace("﻿", "")
    t = t.replace("\xa0", " ")
    return t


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
    src_path = sys.argv[1]
    trans_path = sys.argv[2]
    out_path = sys.argv[3]

    with open(src_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    with open(trans_path, "r", encoding="utf-8") as f:
        translations = json.load(f)

    text_map = {normalize(item["text"]): item["translated_text"] for item in translations}

    misses = 0
    hits = 0
    for slide in data:
        for run in iter_runs(slide):
            raw = run.get("text", "")
            key = normalize(raw)
            if key in text_map:
                run["translated_text"] = text_map[key]
                hits += 1
            else:
                run["translated_text"] = raw
                if raw.strip():
                    misses += 1

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"Wrote {out_path}  (hits={hits}, misses={misses})")


if __name__ == "__main__":
    main()

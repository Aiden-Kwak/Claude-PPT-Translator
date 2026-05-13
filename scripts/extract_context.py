#!/usr/bin/env python3
"""Build a slide-by-slide narrative view of an extracted PPT JSON.

Covers text frames, tables, and slide notes. Read this BEFORE translating
the unique-text pool so each line is translated in the context of its slide.

Usage: extract_context.py <raw_extract.json>
"""
import json
import sys


def join_runs(runs):
    return "".join(r.get("text", "") for r in runs).strip()


def shape_text(shape):
    if shape.get("shape_type") == "table":
        rows_out = []
        for row in shape.get("rows", []):
            cells_out = []
            for cell in row.get("cells", []):
                cell_text = " ".join(
                    join_runs(p.get("runs", []))
                    for p in cell.get("paragraphs", [])
                    if join_runs(p.get("runs", []))
                )
                if cell_text:
                    cells_out.append(cell_text)
            if cells_out:
                rows_out.append(" | ".join(cells_out))
        return "\n".join(rows_out)
    paras = [
        join_runs(p.get("runs", []))
        for p in shape.get("paragraphs", [])
        if join_runs(p.get("runs", []))
    ]
    return "\n".join(paras)


def notes_text(notes):
    if not notes:
        return ""
    paras = [
        join_runs(p.get("runs", []))
        for p in notes.get("paragraphs", [])
        if join_runs(p.get("runs", []))
    ]
    return "\n".join(paras)


def main():
    src = sys.argv[1]
    with open(src, "r", encoding="utf-8") as f:
        data = json.load(f)

    out = []
    for slide in data:
        slide_num = slide["slide_number"]
        chunks = []
        for shape in slide.get("shapes", []):
            t = shape_text(shape)
            if t:
                chunks.append(t)
        nt = notes_text(slide.get("notes"))
        body = "\n\n".join(chunks) if chunks else ""
        block = f"=== Slide {slide_num} ===\n{body}"
        if nt:
            block += f"\n\n[NOTES]\n{nt}"
        out.append(block)

    print("\n\n".join(out))


if __name__ == "__main__":
    main()

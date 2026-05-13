"""PPT 텍스트 추출 - 일반 도형, 표, 그룹(재귀), 슬라이드 노트까지 처리.

출력 JSON 구조:
[
  {
    "slide_number": int,
    "shapes": [ shape_info, ... ],
    "notes": { "paragraphs": [...] } | null
  },
  ...
]

shape_info 유형:
- text_frame: { shape_index: [int,...], shape_name, shape_type: "text_frame", paragraphs }
- table:      { shape_index: [int,...], shape_name, shape_type: "table", rows }
shape_index는 슬라이드 루트에서 도형까지의 인덱스 경로(그룹 재귀 대비). 일반 도형은 길이 1.
"""
import json
import sys
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.enum.text import PP_ALIGN


def get_alignment_name(alignment):
    if alignment is None:
        return None
    mapping = {
        PP_ALIGN.LEFT: "left",
        PP_ALIGN.CENTER: "center",
        PP_ALIGN.RIGHT: "right",
        PP_ALIGN.JUSTIFY: "justify",
    }
    return mapping.get(alignment, None)


def _get_color(run):
    try:
        if run.font.color and run.font.color.rgb:
            return str(run.font.color.rgb)
    except (AttributeError, Exception):
        pass
    return None


def _run_info(run, run_idx):
    return {
        "run_index": run_idx,
        "text": run.text,
        "font_name": run.font.name,
        "font_size": str(run.font.size) if run.font.size else None,
        "bold": run.font.bold,
        "italic": run.font.italic,
        "underline": run.font.underline,
        "color": _get_color(run),
    }


def _paragraphs_from_text_frame(text_frame):
    paragraphs = []
    for para_idx, paragraph in enumerate(text_frame.paragraphs):
        para_info = {
            "para_index": para_idx,
            "alignment": get_alignment_name(paragraph.alignment),
            "runs": [_run_info(r, i) for i, r in enumerate(paragraph.runs)],
        }
        if para_info["runs"]:
            paragraphs.append(para_info)
    return paragraphs


def _shape_to_info(shape, index_path):
    """단일 도형을 처리해 0개 이상의 shape_info를 반환 (그룹은 재귀로 펼침)."""
    results = []

    # 그룹: 재귀
    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        for child_idx, child in enumerate(shape.shapes):
            results.extend(_shape_to_info(child, index_path + [child_idx]))
        return results

    # 텍스트 프레임
    if shape.has_text_frame:
        paragraphs = _paragraphs_from_text_frame(shape.text_frame)
        if paragraphs:
            results.append({
                "shape_index": index_path,
                "shape_name": shape.name,
                "shape_type": "text_frame",
                "paragraphs": paragraphs,
            })

    # 표
    if shape.has_table:
        table_info = {
            "shape_index": index_path,
            "shape_name": shape.name,
            "shape_type": "table",
            "rows": [],
        }
        for row_idx, row in enumerate(shape.table.rows):
            row_info = {"row_index": row_idx, "cells": []}
            for col_idx, cell in enumerate(row.cells):
                paragraphs = _paragraphs_from_text_frame(cell.text_frame)
                if paragraphs:
                    row_info["cells"].append({
                        "col_index": col_idx,
                        "paragraphs": paragraphs,
                    })
            if row_info["cells"]:
                table_info["rows"].append(row_info)
        if table_info["rows"]:
            results.append(table_info)

    return results


def extract(pptx_path):
    prs = Presentation(pptx_path)
    slides_data = []

    for slide_idx, slide in enumerate(prs.slides):
        slide_info = {"slide_number": slide_idx + 1, "shapes": [], "notes": None}

        for shape_idx, shape in enumerate(slide.shapes):
            slide_info["shapes"].extend(_shape_to_info(shape, [shape_idx]))

        # 슬라이드 노트
        if slide.has_notes_slide:
            try:
                notes_tf = slide.notes_slide.notes_text_frame
                paragraphs = _paragraphs_from_text_frame(notes_tf)
                if paragraphs:
                    slide_info["notes"] = {"paragraphs": paragraphs}
            except (AttributeError, Exception):
                pass

        if slide_info["shapes"] or slide_info["notes"]:
            slides_data.append(slide_info)

    return slides_data


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python extract_ppt.py <pptx_path>", file=sys.stderr)
        sys.exit(1)

    result = extract(sys.argv[1])
    print(json.dumps(result, ensure_ascii=False, indent=2))

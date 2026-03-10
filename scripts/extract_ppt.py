"""PPT 텍스트 추출 스크립트 - 슬라이드별 텍스트와 메타데이터를 JSON으로 출력"""
import json
import sys
from pptx import Presentation
from pptx.util import Pt, Emu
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
    except AttributeError:
        pass
    return None


def extract(pptx_path):
    prs = Presentation(pptx_path)
    slides_data = []

    for slide_idx, slide in enumerate(prs.slides):
        slide_info = {"slide_number": slide_idx + 1, "shapes": []}

        for shape_idx, shape in enumerate(slide.shapes):
            # 일반 텍스트 프레임 처리
            if shape.has_text_frame:
                shape_info = {
                    "shape_index": shape_idx,
                    "shape_name": shape.name,
                    "shape_type": "text_frame",
                    "paragraphs": [],
                }

                for para_idx, paragraph in enumerate(shape.text_frame.paragraphs):
                    para_info = {
                        "para_index": para_idx,
                        "alignment": get_alignment_name(paragraph.alignment),
                        "runs": [],
                    }

                    for run_idx, run in enumerate(paragraph.runs):
                        run_info = {
                            "run_index": run_idx,
                            "text": run.text,
                            "font_name": run.font.name,
                            "font_size": str(run.font.size) if run.font.size else None,
                            "bold": run.font.bold,
                            "italic": run.font.italic,
                            "underline": run.font.underline,
                            "color": _get_color(run),
                        }
                        para_info["runs"].append(run_info)

                    if para_info["runs"]:
                        shape_info["paragraphs"].append(para_info)

                if shape_info["paragraphs"]:
                    slide_info["shapes"].append(shape_info)

            # 표(Table) 처리
            if shape.has_table:
                table_info = {
                    "shape_index": shape_idx,
                    "shape_name": shape.name,
                    "shape_type": "table",
                    "rows": [],
                }

                for row_idx, row in enumerate(shape.table.rows):
                    row_info = {"row_index": row_idx, "cells": []}
                    for col_idx, cell in enumerate(row.cells):
                        cell_info = {"col_index": col_idx, "paragraphs": []}
                        for para_idx, paragraph in enumerate(cell.text_frame.paragraphs):
                            para_info = {
                                "para_index": para_idx,
                                "alignment": get_alignment_name(paragraph.alignment),
                                "runs": [],
                            }
                            for run_idx, run in enumerate(paragraph.runs):
                                run_info = {
                                    "run_index": run_idx,
                                    "text": run.text,
                                    "font_name": run.font.name,
                                    "font_size": str(run.font.size) if run.font.size else None,
                                    "bold": run.font.bold,
                                    "italic": run.font.italic,
                                    "underline": run.font.underline,
                                    "color": _get_color(run),
                                }
                                para_info["runs"].append(run_info)
                            if para_info["runs"]:
                                cell_info["paragraphs"].append(para_info)
                        if cell_info["paragraphs"]:
                            row_info["cells"].append(cell_info)
                    if row_info["cells"]:
                        table_info["rows"].append(row_info)

                if table_info["rows"]:
                    slide_info["shapes"].append(table_info)

        if slide_info["shapes"]:
            slides_data.append(slide_info)

    return slides_data


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python extract_ppt.py <pptx_path>", file=sys.stderr)
        sys.exit(1)

    result = extract(sys.argv[1])
    print(json.dumps(result, ensure_ascii=False, indent=2))

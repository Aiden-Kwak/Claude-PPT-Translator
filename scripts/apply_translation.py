"""번역 결과를 PPT에 적용 - 일반 도형·표·그룹(재귀)·슬라이드 노트 + 자동 폰트 축소 지원."""
import json
import sys
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.enum.text import MSO_AUTO_SIZE


def build_maps(translations):
    """slide_number -> 다섯 가지 매핑 반환.
    - tf_map: ('tf', tuple(index_path), para_idx, run_idx) -> translated_text
    - tbl_map: ('tbl', tuple(index_path), row, col, para_idx, run_idx) -> translated_text
    - notes_map: ('notes', para_idx, run_idx) -> translated_text
    """
    by_slide = {}
    for slide in translations:
        slide_num = slide["slide_number"]
        m = by_slide.setdefault(slide_num, {})
        for shape in slide.get("shapes", []):
            shape_idx = tuple(shape["shape_index"])
            shape_type = shape.get("shape_type", "text_frame")
            if shape_type == "table":
                for row in shape.get("rows", []):
                    row_idx = row["row_index"]
                    for cell in row.get("cells", []):
                        col_idx = cell["col_index"]
                        for para in cell.get("paragraphs", []):
                            para_idx = para["para_index"]
                            for run in para["runs"]:
                                run_idx = run["run_index"]
                                m[("tbl", shape_idx, row_idx, col_idx, para_idx, run_idx)] = run["translated_text"]
            else:
                for para in shape.get("paragraphs", []):
                    para_idx = para["para_index"]
                    for run in para["runs"]:
                        run_idx = run["run_index"]
                        m[("tf", shape_idx, para_idx, run_idx)] = run["translated_text"]
        notes = slide.get("notes")
        if notes:
            for para in notes.get("paragraphs", []):
                para_idx = para["para_index"]
                for run in para["runs"]:
                    run_idx = run["run_index"]
                    m[("notes", para_idx, run_idx)] = run["translated_text"]
    return by_slide


def apply_to_text_frame(text_frame, index_path, slide_map, new_font, fit_text=True):
    changed = False
    for para_idx, paragraph in enumerate(text_frame.paragraphs):
        for run_idx, run in enumerate(paragraph.runs):
            key = ("tf", tuple(index_path), para_idx, run_idx)
            if key in slide_map:
                run.text = slide_map[key]
                changed = True
                if new_font:
                    run.font.name = new_font
    if changed and fit_text:
        try:
            text_frame.word_wrap = True
            text_frame.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
        except (AttributeError, Exception):
            pass
    return changed


def apply_to_shape(shape, index_path, slide_map, new_font, fit_text=True):
    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        for child_idx, child in enumerate(shape.shapes):
            apply_to_shape(child, index_path + [child_idx], slide_map, new_font, fit_text)
        return

    if shape.has_text_frame:
        apply_to_text_frame(shape.text_frame, index_path, slide_map, new_font, fit_text)

    if shape.has_table:
        for row_idx, row in enumerate(shape.table.rows):
            for col_idx, cell in enumerate(row.cells):
                tf = cell.text_frame
                changed = False
                for para_idx, paragraph in enumerate(tf.paragraphs):
                    for run_idx, run in enumerate(paragraph.runs):
                        key = ("tbl", tuple(index_path), row_idx, col_idx, para_idx, run_idx)
                        if key in slide_map:
                            run.text = slide_map[key]
                            changed = True
                            if new_font:
                                run.font.name = new_font
                if changed and fit_text:
                    try:
                        tf.word_wrap = True
                    except (AttributeError, Exception):
                        pass


def apply_to_notes(slide, slide_map, new_font):
    if not slide.has_notes_slide:
        return
    try:
        tf = slide.notes_slide.notes_text_frame
    except (AttributeError, Exception):
        return
    for para_idx, paragraph in enumerate(tf.paragraphs):
        for run_idx, run in enumerate(paragraph.runs):
            key = ("notes", para_idx, run_idx)
            if key in slide_map:
                run.text = slide_map[key]
                if new_font:
                    run.font.name = new_font


def apply(pptx_path, translations_json_path, output_path, new_font=None, fit_text=True):
    prs = Presentation(pptx_path)

    with open(translations_json_path, "r", encoding="utf-8") as f:
        translations = json.load(f)

    by_slide = build_maps(translations)

    for slide_idx, slide in enumerate(prs.slides):
        slide_num = slide_idx + 1
        slide_map = by_slide.get(slide_num, {})
        if not slide_map:
            continue
        for shape_idx, shape in enumerate(slide.shapes):
            apply_to_shape(shape, [shape_idx], slide_map, new_font, fit_text)
        apply_to_notes(slide, slide_map, new_font)

    prs.save(output_path)
    print(f"Saved: {output_path}")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print(
            "Usage: python apply_translation.py <pptx_path> <translations_json> <output_path> [font_name] [--no-fit]",
            file=sys.stderr,
        )
        sys.exit(1)

    pptx_path = sys.argv[1]
    translations_json = sys.argv[2]
    output_path = sys.argv[3]
    font_name = None
    fit_text = True
    for arg in sys.argv[4:]:
        if arg == "--no-fit":
            fit_text = False
        else:
            font_name = arg

    apply(pptx_path, translations_json, output_path, font_name, fit_text)

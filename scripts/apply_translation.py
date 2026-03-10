"""번역 결과를 PPT에 적용하는 스크립트 - 원본 서식 유지, 폰트 변경 지원"""
import json
import sys
from pptx import Presentation


def apply(pptx_path, translations_json_path, output_path, new_font=None):
    prs = Presentation(pptx_path)

    with open(translations_json_path, "r", encoding="utf-8") as f:
        translations = json.load(f)

    # 번역 데이터를 빠르게 조회할 수 있도록 딕셔너리로 변환
    trans_map = {}       # text_frame: (slide, shape, para, run) -> translated_text
    table_trans_map = {} # table: (slide, shape, row, col, para, run) -> translated_text
    for slide in translations:
        slide_num = slide["slide_number"]
        for shape in slide["shapes"]:
            shape_idx = shape["shape_index"]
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
                                key = (slide_num, shape_idx, row_idx, col_idx, para_idx, run_idx)
                                table_trans_map[key] = run["translated_text"]
            else:
                for para in shape.get("paragraphs", []):
                    para_idx = para["para_index"]
                    for run in para["runs"]:
                        run_idx = run["run_index"]
                        key = (slide_num, shape_idx, para_idx, run_idx)
                        trans_map[key] = run["translated_text"]

    # PPT에 번역 적용
    for slide_idx, slide in enumerate(prs.slides):
        slide_num = slide_idx + 1
        for shape_idx, shape in enumerate(slide.shapes):
            # 일반 텍스트 프레임
            if shape.has_text_frame:
                for para_idx, paragraph in enumerate(shape.text_frame.paragraphs):
                    for run_idx, run in enumerate(paragraph.runs):
                        key = (slide_num, shape_idx, para_idx, run_idx)
                        if key in trans_map:
                            run.text = trans_map[key]
                            if new_font:
                                run.font.name = new_font
            # 표(Table)
            if shape.has_table:
                for row_idx, row in enumerate(shape.table.rows):
                    for col_idx, cell in enumerate(row.cells):
                        for para_idx, paragraph in enumerate(cell.text_frame.paragraphs):
                            for run_idx, run in enumerate(paragraph.runs):
                                key = (slide_num, shape_idx, row_idx, col_idx, para_idx, run_idx)
                                if key in table_trans_map:
                                    run.text = table_trans_map[key]
                                    if new_font:
                                        run.font.name = new_font

    prs.save(output_path)
    print(f"Saved: {output_path}")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print(
            "Usage: python apply_translation.py <pptx_path> <translations_json> <output_path> [font_name]",
            file=sys.stderr,
        )
        sys.exit(1)

    pptx_path = sys.argv[1]
    translations_json = sys.argv[2]
    output_path = sys.argv[3]
    font_name = sys.argv[4] if len(sys.argv) > 4 else None

    apply(pptx_path, translations_json, output_path, font_name)

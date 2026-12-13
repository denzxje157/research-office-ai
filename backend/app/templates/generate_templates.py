"""Generate clean synthetic development templates (.docx, .xlsx) with SYNTHETIC_DEV metadata.

Run directly:
    uv run python -m app.templates.generate_templates
"""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

TEMPLATE_ORIGIN = "SYNTHETIC_DEV"
TEMPLATES_DIR = Path(__file__).resolve().parent


def _set_cell_shading(cell, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill_hex)
    tc_pr.append(shd)


def _set_table_borders(table, color: str = "BFBFBF", sz: str = "4", val: str = "single") -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), val)
        el.set(qn("w:sz"), sz)
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    tbl_pr.append(borders)


def _set_borderless_table(table) -> None:
    _set_table_borders(table, color="FFFFFF", sz="0", val="none")


def _configure_docx_defaults(doc: Document, title: str, language: str) -> None:
    doc.core_properties.title = title
    doc.core_properties.category = TEMPLATE_ORIGIN
    doc.core_properties.comments = f"template_origin: {TEMPLATE_ORIGIN}; language: {language}"
    doc.core_properties.author = "ResearchOffice AI (SYNTHETIC_DEV)"

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)

    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(0.8)


def create_kehoach_vn_docx(output_path: Path) -> Path:
    """Create Vietnamese administrative plan template (docxtpl-ready)."""
    doc = Document()
    _configure_docx_defaults(doc, "Kế hoạch tổ chức sự kiện (SYNTHETIC_DEV)", "vi")

    # 1. Quốc hiệu / Tiêu ngữ header table
    header_tbl = doc.add_table(rows=2, cols=2)
    header_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_borderless_table(header_tbl)

    left_top = header_tbl.cell(0, 0).paragraphs[0]
    left_top.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = left_top.add_run("{{ organization_unit | upper }}\n")
    r1.bold = True
    r1.font.size = Pt(11)
    r2 = left_top.add_run("BAN TỔ CHỨC SỰ KIỆN")
    r2.bold = True
    r2.font.size = Pt(11)

    right_top = header_tbl.cell(0, 1).paragraphs[0]
    right_top.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r3 = right_top.add_run("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM\n")
    r3.bold = True
    r3.font.size = Pt(11)
    r4 = right_top.add_run("Độc lập - Tự do - Hạnh phúc")
    r4.bold = True
    r4.underline = True
    r4.font.size = Pt(12)

    left_bot = header_tbl.cell(1, 0).paragraphs[0]
    left_bot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    left_bot.add_run("Số: {{ document_number }}")

    right_bot = header_tbl.cell(1, 1).paragraphs[0]
    right_bot.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r5 = right_bot.add_run("{{ issue_location }}, {{ issue_date }}")
    r5.italic = True

    doc.add_paragraph()

    # 2. Title block
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rt = p_title.add_run("KẾ HOẠCH\n")
    rt.bold = True
    rt.font.size = Pt(15)
    rt.font.color.rgb = RGBColor(0x00, 0x33, 0x66)
    rsub = p_title.add_run("Tổ chức {{ event_name }}")
    rsub.bold = True
    rsub.font.size = Pt(13)

    # 3. Canonical EventBrief metadata table (deterministic fields)
    p_meta_hdr = doc.add_paragraph()
    rmh = p_meta_hdr.add_run("THÔNG TIN CHUNG (ĐỒNG BỘ TỪ EVENTBRIEF)")
    rmh.bold = True
    rmh.font.color.rgb = RGBColor(0x00, 0x33, 0x66)

    meta_tbl = doc.add_table(rows=6, cols=2)
    meta_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(meta_tbl, color="003366")
    meta_rows = [
        ("Tên sự kiện", "{{ event_name }}"),
        ("Đơn vị tổ chức", "{{ organization_unit }}"),
        ("Ngày tổ chức", "{{ event_date }}"),
        ("Thời gian", "{{ event_time }}"),
        ("Địa điểm", "{{ location }}"),
        ("Quy mô & Kinh phí dự kiến", "{{ attendee_count }} đại biểu | {{ total_budget }}"),
    ]
    for idx, (label, placeholder) in enumerate(meta_rows):
        c0 = meta_tbl.cell(idx, 0)
        c1 = meta_tbl.cell(idx, 1)
        _set_cell_shading(c0, "EEF3F8")
        p0 = c0.paragraphs[0]
        run0 = p0.add_run(label)
        run0.bold = True
        c1.paragraphs[0].add_run(placeholder)

    doc.add_paragraph()

    # 4. Objectives
    h1 = doc.add_paragraph()
    h1.add_run("I. MỤC ĐÍCH, YÊU CẦU").bold = True
    doc.add_paragraph("{% for item in objectives %}")
    doc.add_paragraph("- {{ item }}")
    doc.add_paragraph("{% endfor %}")

    # 5. Contents
    h2 = doc.add_paragraph()
    h2.add_run("II. NỘI DUNG THỰC HIỆN").bold = True
    doc.add_paragraph("{% for item in contents %}")
    doc.add_paragraph("- {{ item }}")
    doc.add_paragraph("{% endfor %}")

    # 6. Progress schedule table (docxtpl {%tr for ... %})
    h3 = doc.add_paragraph()
    h3.add_run("III. TIẾN ĐỘ THỰC HIỆN").bold = True

    sched_tbl = doc.add_table(rows=4, cols=5)
    sched_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(sched_tbl, color="7F8C8D")
    headers = ["STT", "Thời gian", "Nội dung công việc", "Đơn vị phụ trách", "Sản phẩm"]
    for col_idx, text in enumerate(headers):
        cell = sched_tbl.cell(0, col_idx)
        _set_cell_shading(cell, "003366")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(text)
        r.bold = True
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    sched_tbl.cell(1, 0).paragraphs[0].add_run("{%tr for row in schedule %}")
    sched_tbl.cell(2, 0).paragraphs[0].add_run("{{ row.stt }}")
    sched_tbl.cell(2, 1).paragraphs[0].add_run("{{ row.timeline }}")
    sched_tbl.cell(2, 2).paragraphs[0].add_run("{{ row.task }}")
    sched_tbl.cell(2, 3).paragraphs[0].add_run("{{ row.owner }}")
    sched_tbl.cell(2, 4).paragraphs[0].add_run("{{ row.deliverable }}")
    sched_tbl.cell(3, 0).paragraphs[0].add_run("{%tr endfor %}")

    doc.add_paragraph()

    # 7. Budget & Implementation
    h4 = doc.add_paragraph()
    h4.add_run("IV. KINH PHÍ THỰC HIỆN").bold = True
    doc.add_paragraph("Tổng kinh phí dự kiến: {{ total_budget }}")
    doc.add_paragraph("{{ budget_note }}")

    h5 = doc.add_paragraph()
    h5.add_run("V. TỔ CHỨC THỰC HIỆN").bold = True
    doc.add_paragraph("{{ implementation_notes }}")

    doc.add_paragraph()

    # 8. Signature block
    sig_tbl = doc.add_table(rows=1, cols=2)
    sig_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_borderless_table(sig_tbl)
    sl = sig_tbl.cell(0, 0).paragraphs[0]
    sl.add_run("Nơi nhận:\n- Ban Giám hiệu (để b/c);\n- Các đơn vị liên quan (để t/h);\n- Lưu: VT.")
    sr = sig_tbl.cell(0, 1).paragraphs[0]
    sr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sr_run = sr.add_run("TM. BAN TỔ CHỨC\nTRƯỞNG BAN\n\n\n(Ký, ghi rõ họ tên)")
    sr_run.bold = True

    doc.save(output_path)
    return output_path


def create_plan_en_docx(output_path: Path) -> Path:
    """Create English academic event/research plan template (docxtpl-ready)."""
    doc = Document()
    _configure_docx_defaults(doc, "Academic Event & Research Plan (SYNTHETIC_DEV)", "en")

    p_org = doc.add_paragraph()
    p_org.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_org = p_org.add_run("{{ organization_unit | upper }}\n")
    r_org.bold = True
    r_org.font.size = Pt(12)
    p_org.add_run("Ref: {{ document_number }} | {{ issue_location }}, {{ issue_date }}")

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rt = p_title.add_run("IMPLEMENTATION PLAN\n")
    rt.bold = True
    rt.font.size = Pt(15)
    rt.font.color.rgb = RGBColor(0x00, 0x33, 0x66)
    rsub = p_title.add_run("{{ event_name }}")
    rsub.bold = True
    rsub.font.size = Pt(13)

    meta_tbl = doc.add_table(rows=6, cols=2)
    meta_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(meta_tbl, color="003366")
    meta_rows = [
        ("Event / Project Title", "{{ event_name }}"),
        ("Host Organization", "{{ organization_unit }}"),
        ("Event Date", "{{ event_date }}"),
        ("Event Time", "{{ event_time }}"),
        ("Venue / Location", "{{ location }}"),
        ("Participants & Total Budget", "{{ attendee_count }} participants | {{ total_budget }}"),
    ]
    for idx, (label, placeholder) in enumerate(meta_rows):
        c0 = meta_tbl.cell(idx, 0)
        c1 = meta_tbl.cell(idx, 1)
        _set_cell_shading(c0, "EEF3F8")
        c0.paragraphs[0].add_run(label).bold = True
        c1.paragraphs[0].add_run(placeholder)

    doc.add_paragraph()

    doc.add_paragraph().add_run("1. OBJECTIVES").bold = True
    doc.add_paragraph("{% for item in objectives %}")
    doc.add_paragraph("- {{ item }}")
    doc.add_paragraph("{% endfor %}")

    doc.add_paragraph().add_run("2. PROGRAM & ACTIVITIES").bold = True
    doc.add_paragraph("{% for item in contents %}")
    doc.add_paragraph("- {{ item }}")
    doc.add_paragraph("{% endfor %}")

    doc.add_paragraph().add_run("3. EXECUTION TIMELINE").bold = True
    sched_tbl = doc.add_table(rows=4, cols=5)
    sched_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(sched_tbl, color="7F8C8D")
    headers = ["No.", "Timeline", "Task", "Owner", "Deliverable"]
    for col_idx, text in enumerate(headers):
        cell = sched_tbl.cell(0, col_idx)
        _set_cell_shading(cell, "003366")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(text)
        r.bold = True
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    sched_tbl.cell(1, 0).paragraphs[0].add_run("{%tr for row in schedule %}")
    sched_tbl.cell(2, 0).paragraphs[0].add_run("{{ row.stt }}")
    sched_tbl.cell(2, 1).paragraphs[0].add_run("{{ row.timeline }}")
    sched_tbl.cell(2, 2).paragraphs[0].add_run("{{ row.task }}")
    sched_tbl.cell(2, 3).paragraphs[0].add_run("{{ row.owner }}")
    sched_tbl.cell(2, 4).paragraphs[0].add_run("{{ row.deliverable }}")
    sched_tbl.cell(3, 0).paragraphs[0].add_run("{%tr endfor %}")

    doc.add_paragraph()

    doc.add_paragraph().add_run("4. BUDGET ALLOCATION").bold = True
    doc.add_paragraph("Estimated Total Budget: {{ total_budget }}")
    doc.add_paragraph("{{ budget_note }}")

    doc.add_paragraph().add_run("5. GOVERNANCE & IMPLEMENTATION").bold = True
    doc.add_paragraph("{{ implementation_notes }}")

    doc.save(output_path)
    return output_path


def _create_budget_workbook(output_path: Path, language: str) -> Path:
    """Create standardized openpyxl budget template with formula columns (D=Qty, E=Price, F=D*E)."""
    wb = Workbook()
    ws = wb.active

    is_vi = language == "vi"
    ws.title = "DuToan" if is_vi else "Budget"

    title_font = Font(name="Calibri", size=15, bold=True, color="003366")
    label_font = Font(name="Calibri", size=11, bold=True, color="1F2937")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="003366", end_color="003366", fill_type="solid")
    meta_fill = PatternFill(start_color="EEF3F8", end_color="EEF3F8", fill_type="solid")
    thin_side = Side(style="thin", color="BFBFBF")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    ws.merge_cells("A1:J1")
    ws["A1"] = (
        "BẢNG DỰ TOÁN KINH PHÍ TỔ CHỨC SỰ KIỆN"
        if is_vi
        else "EVENT & RESEARCH BUDGET ESTIMATE"
    )
    ws["A1"].font = title_font
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 28

    meta_labels = (
        [
            (2, "Đơn vị tổ chức:", "{{ organization_unit }}"),
            (3, "Tên sự kiện:", "{{ event_name }}"),
            (4, "Ngày tổ chức:", "{{ event_date }}"),
            (5, "Thời gian:", "{{ event_time }}"),
            (6, "Địa điểm:", "{{ location }}"),
            (7, "Ngân sách phê duyệt (VNĐ):", 0),
        ]
        if is_vi
        else [
            (2, "Organization:", "{{ organization_unit }}"),
            (3, "Event Title:", "{{ event_name }}"),
            (4, "Event Date:", "{{ event_date }}"),
            (5, "Event Time:", "{{ event_time }}"),
            (6, "Location:", "{{ location }}"),
            (7, "Approved Budget (VND):", 0),
        ]
    )

    for row_num, label_text, default_val in meta_labels:
        ws.merge_cells(start_row=row_num, start_column=1, end_row=row_num, end_column=2)
        ws.merge_cells(start_row=row_num, start_column=3, end_row=row_num, end_column=10)
        label_cell = ws.cell(row=row_num, column=1, value=label_text)
        label_cell.font = label_font
        label_cell.fill = meta_fill
        label_cell.alignment = Alignment(horizontal="left", vertical="center")
        ws.cell(row=row_num, column=2).fill = meta_fill

        value_cell = ws.cell(row=row_num, column=3, value=default_val)
        value_cell.alignment = Alignment(horizontal="left", vertical="center")
        if row_num == 7:
            value_cell.number_format = "#,##0"
        ws.row_dimensions[row_num].height = 20

    # Table headers at Row 9
    # D = Quantity, E = Unit Price, F = =D{row}*E{row}
    headers = (
        [
            "STT",
            "Hạng mục chi",
            "Đơn vị tính",
            "Số lượng",
            "Đơn giá (VNĐ)",
            "Thành tiền (VNĐ)",
            "Mã định mức / Căn cứ",
            "Định mức tối đa (VNĐ)",
            "Trạng thái định mức",
            "Ghi chú",
        ]
        if is_vi
        else [
            "No.",
            "Budget Item",
            "Unit",
            "Quantity",
            "Unit Price (VND)",
            "Subtotal (VND)",
            "Rule / Source ID",
            "Max Unit Norm (VND)",
            "Norm Status",
            "Notes",
        ]
    )

    for col_idx, title in enumerate(headers, start=1):
        cell = ws.cell(row=9, column=col_idx, value=title)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = cell_border
    ws.row_dimensions[9].height = 28

    col_widths = {
        "A": 8,
        "B": 36,
        "C": 14,
        "D": 12,
        "E": 18,
        "F": 20,
        "G": 22,
        "H": 22,
        "I": 22,
        "J": 30,
    }
    for col_letter, width in col_widths.items():
        ws.column_dimensions[col_letter].width = width

    # Landscape print layout fitted to 1 page wide
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

    # Metadata sheet (hidden from normal print/view; readable by validator)
    meta_ws = wb.create_sheet(title="_META")
    meta_ws.sheet_state = "hidden"
    meta_ws["A1"] = "key"
    meta_ws["B1"] = "value"
    meta_entries = [
        ("template_origin", TEMPLATE_ORIGIN),
        ("language", language),
        ("version", "1.0.0"),
        ("brief_hash", ""),
        ("table_header_row", 9),
        ("data_start_row", 10),
    ]
    for idx, (k, v) in enumerate(meta_entries, start=2):
        meta_ws[f"A{idx}"] = k
        meta_ws[f"B{idx}"] = v

    wb.properties.category = TEMPLATE_ORIGIN
    wb.properties.description = f"template_origin={TEMPLATE_ORIGIN}; language={language}"
    wb.save(output_path)
    return output_path


def generate_all_templates(target_dir: Path | None = None) -> dict[str, Path]:
    """Generate all synthetic Phase 2 templates into target_dir."""
    out_dir = target_dir or TEMPLATES_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    return {
        "KeHoach_VN.docx": create_kehoach_vn_docx(out_dir / "KeHoach_VN.docx"),
        "Plan_EN.docx": create_plan_en_docx(out_dir / "Plan_EN.docx"),
        "DuToan_VN.xlsx": _create_budget_workbook(out_dir / "DuToan_VN.xlsx", language="vi"),
        "Budget_EN.xlsx": _create_budget_workbook(out_dir / "Budget_EN.xlsx", language="en"),
    }


if __name__ == "__main__":
    generated = generate_all_templates()
    for name, path in generated.items():
        print(f"Generated {name}: {path}")

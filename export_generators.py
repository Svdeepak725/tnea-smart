from datetime import datetime
from html import escape
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle


def create_final_choices_workbook(rows, preferences):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Final Choices"
    headers = [
        "Priority", "College Code", "College Name", "Branch Code", "Branch Name",
        "District", "Community", "Available Community Seats", "Counselling Stage", "Matrix Quota",
    ]
    sheet.merge_cells("A1:J1")
    sheet["A1"] = "TNEA SmartPath | Final College Choices"
    sheet["A1"].font = Font(name="Aptos Display", size=17, bold=True, color="FFFFFF")
    sheet["A1"].fill = PatternFill("solid", fgColor="172D4E")
    sheet["A1"].alignment = Alignment(vertical="center")
    sheet.row_dimensions[1].height = 32
    sheet.merge_cells("A2:J2")
    sheet["A2"] = f"Generated {preferences['Generated date']}"
    sheet["A2"].font = Font(name="Aptos", size=10, italic=True, color="53647D")
    header_row = 4
    for column, value in enumerate(headers, start=1):
        cell = sheet.cell(header_row, column, value)
        cell.font = Font(name="Aptos", size=10, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="29466D")
        cell.alignment = Alignment(vertical="center", horizontal="left", wrap_text=True)
    sheet.row_dimensions[header_row].height = 30

    widths = [10, 15, 42, 13, 39, 20, 13, 25, 22, 28]
    for column, width in enumerate(widths, start=1):
        sheet.column_dimensions[chr(64 + column)].width = width
    thin_gray = Side(style="thin", color="D8E0EA")
    for row_index, row in enumerate(rows, start=header_row + 1):
        values = [row[key] for key in (
            "priority", "college_code", "college_name", "branch_code", "branch_name",
            "district", "community", "available_community_seats", "counselling_stage", "matrix_quota",
        )]
        for column, value in enumerate(values, start=1):
            cell = sheet.cell(row_index, column, value)
            cell.font = Font(name="Aptos", size=10, color="263852")
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = Border(left=thin_gray, right=thin_gray, top=thin_gray, bottom=thin_gray)
            if row_index % 2:
                cell.fill = PatternFill("solid", fgColor="F4F7FB")
        wrapped_lines = max(
            1,
            (len(str(row["college_name"])) // 40) + 1,
            (len(str(row["branch_name"])) // 38) + 1,
        )
        sheet.row_dimensions[row_index].height = max(22, min(90, wrapped_lines * 16))
    last_row = header_row + len(rows)
    sheet.freeze_panes = "A5"
    sheet.auto_filter.ref = f"A{header_row}:J{last_row}"
    sheet.sheet_view.showGridLines = False
    sheet.print_title_rows = f"1:{header_row}"

    preferences_sheet = workbook.create_sheet("Student Preferences")
    preferences_sheet.merge_cells("A1:B1")
    preferences_sheet["A1"] = "TNEA SmartPath | Student Preferences"
    preferences_sheet["A1"].font = Font(name="Aptos Display", size=16, bold=True, color="FFFFFF")
    preferences_sheet["A1"].fill = PatternFill("solid", fgColor="172D4E")
    preferences_sheet.row_dimensions[1].height = 30
    preferences_sheet.append(["Preference", "Selected value"])
    for cell in preferences_sheet[2]:
        cell.font = Font(name="Aptos", size=10, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="29466D")
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    for label, value in preferences.items():
        row_index = preferences_sheet.max_row + 1
        preferences_sheet.append([label, value])
        preferences_sheet.cell(row_index, 1).font = Font(name="Aptos", size=10, bold=True, color="263852")
        for cell in preferences_sheet[row_index]:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = Border(bottom=thin_gray)
        preferences_sheet.row_dimensions[row_index].height = max(24, min(100, (len(str(value)) // 75 + 1) * 16))
    preferences_sheet.column_dimensions["A"].width = 26
    preferences_sheet.column_dimensions["B"].width = 100
    preferences_sheet.freeze_panes = "A3"
    preferences_sheet.sheet_view.showGridLines = False
    return workbook


def create_final_choices_pdf(rows, preferences):
    buffer = BytesIO()
    page_width, page_height = A4
    navy = colors.HexColor("#172D4E")
    gold = colors.HexColor("#C4A052")
    styles = getSampleStyleSheet()
    body = ParagraphStyle("ExportBody", parent=styles["BodyText"], fontName="Helvetica", fontSize=9.2, leading=11.5, textColor=colors.HexColor("#25364F"))
    table_body = ParagraphStyle("ExportTableBody", parent=body, fontSize=9, leading=10.5)
    table_header = ParagraphStyle("ExportTableHeader", parent=table_body, fontName="Helvetica-Bold", textColor=colors.white)
    section = ParagraphStyle("ExportSection", parent=styles["Heading2"], fontName="Helvetica-Bold", fontSize=12, leading=15, textColor=navy, spaceBefore=8, spaceAfter=6)
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm,
        topMargin=33 * mm, bottomMargin=20 * mm,
        title="TNEA SmartPath - Final College Choice List",
        author="TNEA SmartPath",
    )

    def draw_page(canvas, document):
        canvas.saveState()
        canvas.setFillColor(navy)
        canvas.roundRect(12 * mm, page_height - 17 * mm, 10 * mm, 10 * mm, 2 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawCentredString(17 * mm, page_height - 13.5 * mm, "T")
        canvas.setFillColor(navy)
        canvas.setFont("Helvetica-Bold", 11)
        canvas.drawString(25 * mm, page_height - 12.5 * mm, "TNEA SmartPath")
        canvas.setFillColor(gold)
        canvas.setFont("Helvetica-Bold", 16)
        canvas.drawString(12 * mm, page_height - 26 * mm, "Final College Choice List")
        canvas.setFillColor(colors.HexColor("#66758A"))
        canvas.setFont("Helvetica", 8.5)
        canvas.drawRightString(page_width - 12 * mm, page_height - 26 * mm, f"Generated {preferences['Generated date']}")
        canvas.setStrokeColor(colors.HexColor("#DCE3EC"))
        canvas.line(12 * mm, page_height - 30 * mm, page_width - 12 * mm, page_height - 30 * mm)
        canvas.line(12 * mm, 14 * mm, page_width - 12 * mm, 14 * mm)
        canvas.setFillColor(colors.HexColor("#66758A"))
        canvas.setFont("Helvetica", 9)
        canvas.drawString(12 * mm, 9 * mm, "Seat availability is a reference based on the uploaded seat matrix and does not guarantee admission.")
        canvas.drawRightString(page_width - 12 * mm, 9 * mm, f"Page {document.page}")
        canvas.restoreState()

    story = [Paragraph("Student Preferences", section)]
    for label in ("Selected community", "Counselling stage", "Matrix quota", "Selected districts", "Selected branches"):
        story.append(Paragraph(f"<b>{escape(label)}:</b> {escape(str(preferences[label]))}", body))
        story.append(Spacer(1, 2))
    story.extend([Spacer(1, 5), Paragraph("Final Choices", section)])

    headers = ["Priority", "College Code", "College Name", "Branch Code", "Branch Name", "District", "Available Community Seats"]
    table_data = [[Paragraph(escape(value), table_header) for value in headers]]
    for row in rows:
        table_data.append([
            Paragraph(str(row["priority"]), table_body),
            Paragraph(escape(row["college_code"]), table_body),
            Paragraph(escape(row["college_name"]), table_body),
            Paragraph(escape(row["branch_code"]), table_body),
            Paragraph(escape(row["branch_name"]), table_body),
            Paragraph(escape(row["district"]), table_body),
            Paragraph(str(row["available_community_seats"]), table_body),
        ])
    column_widths = [14 * mm, 17 * mm, 33 * mm, 17 * mm, 37 * mm, 20 * mm, 36 * mm]
    choice_table = LongTable(table_data, colWidths=column_widths, repeatRows=1, splitByRow=1, hAlign="LEFT")
    choice_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5FA")]),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CCD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(choice_table)
    doc.build(story, onFirstPage=draw_page, onLaterPages=draw_page)
    buffer.seek(0)
    return buffer

import re
import html
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable, Table, TableStyle
from reportlab.lib.units import inch


class PDFGeneratorTool:
    """
    Converts synthesized markdown research reports into interactive,
    user-friendly, professionally styled PDF documents supporting tables and callouts.
    """

    def __init__(self, output_filename: str = "output.pdf"):
        self.output_filename = output_filename
        self.styles = getSampleStyleSheet()

        # Custom user-friendly styles
        self.styles.add(ParagraphStyle(
            name="ReportTitle",
            parent=self.styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=22,
            leading=26,
            textColor=colors.HexColor("#1A365D"),
            spaceAfter=15,
            alignment=0
        ))

        self.styles.add(ParagraphStyle(
            name="ReportH1",
            parent=self.styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=19,
            textColor=colors.HexColor("#2B6CB0"),
            spaceBefore=14,
            spaceAfter=8,
            keepWithNext=True
        ))

        self.styles.add(ParagraphStyle(
            name="ReportH2",
            parent=self.styles["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12.5,
            leading=16,
            textColor=colors.HexColor("#2C5282"),
            spaceBefore=10,
            spaceAfter=6,
            keepWithNext=True
        ))

        self.styles.add(ParagraphStyle(
            name="ReportBody",
            parent=self.styles["BodyText"],
            fontName="Helvetica",
            fontSize=10,
            leading=14.5,
            textColor=colors.HexColor("#2D3748"),
            spaceAfter=8
        ))

        self.styles.add(ParagraphStyle(
            name="ReportBullet",
            parent=self.styles["BodyText"],
            fontName="Helvetica",
            fontSize=10,
            leading=14.5,
            textColor=colors.HexColor("#2D3748"),
            leftIndent=15,
            spaceAfter=4
        ))

        self.styles.add(ParagraphStyle(
            name="ReportQuote",
            parent=self.styles["BodyText"],
            fontName="Helvetica-Oblique",
            fontSize=9.5,
            leading=14,
            textColor=colors.HexColor("#4A5568"),
            leftIndent=20,
            rightIndent=20,
            spaceBefore=4,
            spaceAfter=6
        ))

        self.styles.add(ParagraphStyle(
            name="TableCell",
            parent=self.styles["BodyText"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#1A202C")
        ))

        self.styles.add(ParagraphStyle(
            name="TableHeader",
            parent=self.styles["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=colors.white
        ))

    def _clean_text(self, text: str) -> str:
        # Escape stray HTML entities
        cleaned = html.escape(text, quote=False)
        # Restore basic bold and code tags
        cleaned = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', cleaned)
        cleaned = re.sub(r'`(.*?)`', r'<font name="Courier" color="#C53030">\1</font>', cleaned)
        return cleaned

    def generate_pdf(self, markdown_text: str, filename: str | None = None) -> str:
        out_file = filename or self.output_filename
        doc = SimpleDocTemplate(
            out_file,
            pagesize=letter,
            rightMargin=0.7 * inch,
            leftMargin=0.7 * inch,
            topMargin=0.7 * inch,
            bottomMargin=0.7 * inch
        )

        story = []
        lines = markdown_text.split("\n")
        idx = 0

        while idx < len(lines):
            line_str = lines[idx].strip()
            if not line_str:
                story.append(Spacer(1, 5))
                idx += 1
                continue

            # Detect Markdown Table
            if line_str.startswith("|") and line_str.endswith("|"):
                table_rows = []
                while idx < len(lines) and lines[idx].strip().startswith("|"):
                    row_text = lines[idx].strip()
                    if "---" in row_text:
                        idx += 1
                        continue
                    cells = [c.strip() for c in row_text.split("|")[1:-1]]
                    table_rows.append(cells)
                    idx += 1

                if table_rows:
                    formatted_rows = []
                    for r_idx, row in enumerate(table_rows):
                        row_cells = []
                        for cell in row:
                            style = self.styles["TableHeader"] if r_idx == 0 else self.styles["TableCell"]
                            row_cells.append(Paragraph(self._clean_text(cell), style))
                        formatted_rows.append(row_cells)

                    t = Table(formatted_rows, repeatRows=1)
                    t.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor("#2B6CB0")),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                        ('TOPPADDING', (0, 0), (-1, -1), 6),
                        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E0")),
                        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7FAFC")]),
                    ]))
                    story.append(Spacer(1, 6))
                    story.append(t)
                    story.append(Spacer(1, 8))
                continue

            clean_line = self._clean_text(line_str)

            if clean_line.startswith("# "):
                title_text = clean_line[2:].strip()
                story.append(Paragraph(title_text, self.styles["ReportTitle"]))
                story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#3182CE"), spaceBefore=4, spaceAfter=12))
            elif clean_line.startswith("## "):
                h1_text = clean_line[3:].strip()
                story.append(Spacer(1, 6))
                story.append(Paragraph(h1_text, self.styles["ReportH1"]))
                story.append(HRFlowable(width="100%", thickness=0.75, color=colors.HexColor("#E2E8F0"), spaceBefore=2, spaceAfter=6))
            elif clean_line.startswith("### "):
                h2_text = clean_line[4:].strip()
                story.append(Paragraph(h2_text, self.styles["ReportH2"]))
            elif clean_line.startswith("- ") or clean_line.startswith("* "):
                bullet_text = clean_line[2:].strip()
                story.append(Paragraph(f"&bull; {bullet_text}", self.styles["ReportBullet"]))
            elif clean_line.startswith("&gt; ") or clean_line.startswith("> "):
                quote_text = re.sub(r'^(&gt;|>)\s*', '', clean_line)
                story.append(Paragraph(quote_text, self.styles["ReportQuote"]))
            else:
                story.append(Paragraph(clean_line, self.styles["ReportBody"]))

            idx += 1

        doc.build(story)
        print(f"[PDF Generator] Successfully generated user-friendly interactive PDF report: '{out_file}'")
        return out_file

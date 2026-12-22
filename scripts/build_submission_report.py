"""Render the editable academic report as a six-page review PDF.

Install reportlab to build. The Markdown source uses headings, bold spans
and paragraphs separated by blank lines.
"""
import html
import pathlib
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'docs/SUBMISSION_REPORT.md'
OUTPUT = ROOT / 'output/pdf/TenderAI-submission-report.pdf'


def rich(text):
    text = html.escape(text)
    text = re.sub(r'`(.+?)`', r'<font name="Courier">\1</font>', text)
    text = re.sub(r'\[(.+?)\]\((.+?)\)', r'<u>\1</u>', text)
    return re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(OUTPUT), pagesize=A4, rightMargin=53, leftMargin=53,
                            topMargin=75, bottomMargin=58, title='TenderAI academic project report',
                            author='TenderAI project team')
    styles = {
        'title': ParagraphStyle('title', fontName='Helvetica-Bold', fontSize=26, leading=31,
                                textColor=colors.HexColor('#17385c'), spaceAfter=12),
        'section': ParagraphStyle('section', fontName='Helvetica-Bold', fontSize=18, leading=23,
                                  textColor=colors.HexColor('#176a76'), spaceAfter=12),
        'sub': ParagraphStyle('sub', fontName='Helvetica-Bold', fontSize=13, leading=17,
                              textColor=colors.HexColor('#17385c'), spaceBefore=9, spaceAfter=5,
                              keepWithNext=True),
        'body': ParagraphStyle('body', fontName='Helvetica', fontSize=10.5, leading=14.5,
                               textColor=colors.HexColor('#26384b'), alignment=TA_LEFT, spaceAfter=8),
    }
    story = []
    for index, page in enumerate(SOURCE.read_text(encoding='utf-8').split('<!-- pagebreak -->')):
        if index:
            story.append(PageBreak())
        lines = page.splitlines()
        position = 0
        while position < len(lines):
            line = lines[position].strip()
            if not line:
                position += 1
                continue
            if line.startswith('|'):
                rows = []
                while position < len(lines) and lines[position].strip().startswith('|'):
                    cells = [cell.strip() for cell in lines[position].strip().strip('|').split('|')]
                    position += 1
                    if cells and all(re.fullmatch(r':?-{3,}:?', cell) for cell in cells):
                        continue
                    table_cell = ParagraphStyle('table_cell', parent=styles['body'], fontSize=9.5, leading=12)
                    rows.append([Paragraph(rich(cell), table_cell) for cell in cells])
                if len(rows[0]) == 4 and rows[0][0].getPlainText() == 'Outcome':
                    ratios = (0.15, 0.15, 0.42, 0.28)
                else:
                    ratios = (1 / len(rows[0]),) * len(rows[0])
                widths = [doc.width * ratio for ratio in ratios]
                table = Table(rows, colWidths=widths, repeatRows=1, hAlign='LEFT')
                table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e7eff4')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#17385c')),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#b7c8d5')),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 5),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 5),
                    ('TOPPADDING', (0, 0), (-1, -1), 3),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
                ]))
                story.append(table)
                story.append(Spacer(1, 6))
                continue
            if line.startswith('### '):
                story.append(Paragraph(rich(line[4:]), styles['sub']))
            elif line.startswith('## '):
                story.append(Paragraph(rich(line[3:]), styles['section']))
            elif line.startswith('# '):
                story.append(Paragraph(rich(line[2:]), styles['title']))
            else:
                story.append(Paragraph(rich(line), styles['body']))
            position += 1

    def decorate(canvas, document):
        width, height = A4
        canvas.setStrokeColor(colors.HexColor('#b7c8d5'))
        canvas.line(53, height - 53, width - 53, height - 53)
        canvas.setFont('Helvetica-Bold', 9)
        canvas.setFillColor(colors.HexColor('#17385c'))
        canvas.drawString(53, height - 40, 'TENDERAI  /  RESEARCH PROTOTYPE')
        canvas.setFont('Helvetica', 8)
        canvas.drawRightString(width - 53, height - 40, 'REVIEW DRAFT')
        canvas.line(53, 43, width - 53, 43)
        canvas.drawString(53, 29, 'Academic project report  |  December 2026')
        canvas.drawRightString(width - 53, 29, str(document.page))

    doc.build(story, onFirstPage=decorate, onLaterPages=decorate)
    print(OUTPUT)


if __name__ == '__main__':
    main()

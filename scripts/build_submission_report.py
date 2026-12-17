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
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'docs/SUBMISSION_REPORT.md'
OUTPUT = ROOT / 'output/pdf/TenderAI-submission-report.pdf'


def rich(text):
    text = html.escape(text)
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
        'body': ParagraphStyle('body', fontName='Helvetica', fontSize=11.5, leading=17,
                               textColor=colors.HexColor('#26384b'), alignment=TA_LEFT, spaceAfter=8),
    }
    story = []
    for index, page in enumerate(SOURCE.read_text(encoding='utf-8').split('<!-- pagebreak -->')):
        if index:
            story.append(PageBreak())
        for line in page.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith('### '):
                story.append(Paragraph(rich(line[4:]), styles['sub']))
            elif line.startswith('## '):
                story.append(Paragraph(rich(line[3:]), styles['section']))
            elif line.startswith('# '):
                story.append(Paragraph(rich(line[2:]), styles['title']))
            else:
                story.append(Paragraph(rich(line), styles['body']))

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

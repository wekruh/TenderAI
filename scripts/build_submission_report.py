"""Render the local report text file, which is not stored in Git, as an A4 PDF.

The Markdown uses headings, bold spans, paragraphs, pipe tables, and figures
written as ![Caption](docs/figures/name.ext). Two figures on one line are
placed side by side. A line `<!-- widths: 0.3,0.7 -->` directly above a table
sets its column widths as fractions of the text width. Pages are separated by
`<!-- pagebreak -->`.

SVG figures are redrawn from the saved results by scripts/build_report_figures.py,
so the PDF carries vector charts. PNG figures are embedded as images.

Team names are not stored in the repository. Pass them with --team FILE, a
plain text file whose text replaces the placeholder in the PDF only.

Install reportlab (see requirements-report.txt) to build:
    python scripts/build_submission_report.py [--team FILE]
"""
import argparse
import html
import os
import pathlib
import re
import sys

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (CondPageBreak, Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'outputs/report/SUBMISSION_REPORT.md'
OUTPUT = ROOT / 'output/pdf/TenderAI-submission-report.pdf'
PLACEHOLDER = '[names and student numbers]'

sys.path.insert(0, str(ROOT / 'scripts'))

def register_fonts():
    """Use Arial when present (it has the Turkish dotless i); otherwise Helvetica."""
    fonts = pathlib.Path(os.environ.get('WINDIR', '')) / 'Fonts'
    regular = fonts / 'arial.ttf'
    bold = fonts / 'arialbd.ttf'
    if regular.exists() and bold.exists():
        pdfmetrics.registerFont(TTFont('Arial', str(regular)))
        pdfmetrics.registerFont(TTFont('Arial-Bold', str(bold)))
        from reportlab.pdfbase.pdfmetrics import registerFontFamily
        registerFontFamily('Arial', normal='Arial', bold='Arial-Bold', italic='Arial', boldItalic='Arial-Bold')
        return 'Arial'
    return 'Helvetica'


FONT = register_fonts()
INK = colors.HexColor('#1B2B36')
BLUE = colors.HexColor('#005A70')
RULE = colors.HexColor('#B7C8D5')
HEAD = colors.HexColor('#E7EFF4')
MARGIN = 53


def rich(text):
    text = html.escape(text, quote=False)
    text = re.sub(r'`(.+?)`', r'<font name="Courier">\1</font>', text)
    text = re.sub(r'\[(.+?)\]\((.+?)\)', r'<u>\1</u>', text)
    return re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)


def styles():
    return {
        'title': ParagraphStyle('title', fontName=FONT + '-Bold', fontSize=20, leading=24,
                                textColor=colors.HexColor('#17385c'), spaceAfter=4),
        'subtitle': ParagraphStyle('subtitle', fontName=FONT, fontSize=10, leading=13,
                                   textColor=colors.HexColor('#26384b'), spaceAfter=2),
        'section': ParagraphStyle('section', fontName=FONT + '-Bold', fontSize=13, leading=16,
                                  textColor=BLUE, spaceBefore=6, spaceAfter=4, keepWithNext=True),
        'sub': ParagraphStyle('sub', fontName=FONT + '-Bold', fontSize=10.5, leading=13,
                              textColor=colors.HexColor('#17385c'), spaceBefore=4, spaceAfter=2,
                              keepWithNext=True),
        'body': ParagraphStyle('body', fontName=FONT, fontSize=9.6, leading=12.6,
                               textColor=INK, alignment=TA_LEFT, spaceAfter=4.5),
        'body_next': ParagraphStyle('body_next', fontName=FONT, fontSize=9.6, leading=12.6,
                                    textColor=INK, alignment=TA_LEFT, spaceAfter=4.5, keepWithNext=True),
        'caption': ParagraphStyle('caption', fontName=FONT, fontSize=8.3, leading=10.4,
                                  textColor=colors.HexColor('#3d4f5f'), alignment=TA_CENTER,
                                  spaceBefore=2, spaceAfter=6),
        'table_caption': ParagraphStyle('table_caption', fontName=FONT + '-Bold', fontSize=8.6,
                                        leading=10.6, textColor=colors.HexColor('#17385c'),
                                        spaceBefore=3, spaceAfter=2, keepWithNext=True),
        'bullet': ParagraphStyle('bullet', fontName=FONT, fontSize=9.6, leading=12.6,
                                 textColor=INK, leftIndent=12, bulletIndent=2, spaceAfter=3),
        'cell': ParagraphStyle('cell', fontName=FONT, fontSize=8.1, leading=9.9,
                               textColor=INK),
        'cell_num': ParagraphStyle('cell_num', fontName=FONT, fontSize=8.1, leading=9.9,
                                   textColor=INK, alignment=TA_RIGHT),
        'cell_num_head': ParagraphStyle('cell_num_head', fontName=FONT + '-Bold', fontSize=8.1,
                                        leading=9.9, textColor=colors.HexColor('#17385c'),
                                        alignment=TA_RIGHT),
        'cell_head': ParagraphStyle('cell_head', fontName=FONT + '-Bold', fontSize=8.1,
                                    leading=9.9, textColor=colors.HexColor('#17385c')),
    }


def figure_drawings():
    from build_report_figures import figure_drawings as drawings
    return drawings()


def image_flowable(path, width, drawings):
    """Return a flowable of the requested width for an SVG drawing or a PNG file."""
    name = pathlib.Path(path).name
    if path.endswith('.svg'):
        drawing = drawings[name]
        scale = width / drawing.width
        drawing.transform = (scale, 0, 0, scale, 0, 0)
        drawing.width, drawing.height = width, drawing.height * scale
        return drawing
    image = Image(str(ROOT / path))
    ratio = image.imageHeight / image.imageWidth
    image.drawWidth, image.drawHeight = width, width * ratio
    return image


def parse_table(lines, position, styles_):
    rows = []
    while position < len(lines) and lines[position].strip().startswith('|'):
        cells = [cell.strip() for cell in lines[position].strip().strip('|').split('|')]
        position += 1
        if cells and all(re.fullmatch(r':?-{3,}:?', cell) for cell in cells):
            continue
        rows.append(cells)
    return rows, position


def build_table(rows, widths_fraction, usable, styles_):
    columns = len(rows[0])
    if widths_fraction is None:
        widths_fraction = [1 / columns] * columns
    numeric = [all(re.fullmatch(r'[-+]?[\d.,]+%?', row[c]) or row[c] in ('', '-')
                   for row in rows[1:] if c < len(row)) for c in range(columns)]
    cells = []
    for r, row in enumerate(rows):
        line = []
        for c, cell in enumerate(row):
            if numeric[c]:
                style = styles_['cell_num_head'] if r == 0 else styles_['cell_num']
            else:
                style = styles_['cell_head'] if r == 0 else styles_['cell']
            line.append(Paragraph(rich(cell), style))
        cells.append(line)
    table = Table(cells, colWidths=[usable * w for w in widths_fraction], repeatRows=1, hAlign='LEFT')
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), HEAD),
        ('GRID', (0, 0), (-1, -1), 0.4, RULE),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING', (0, 0), (-1, -1), 2.2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2.2),
    ]))
    return table


def story_from_markdown(markdown, team, usable):
    st = styles()
    drawings = figure_drawings()
    story = []
    if team:
        markdown = markdown.replace(PLACEHOLDER, team)
    pages = markdown.split('<!-- pagebreak -->')
    for index, page in enumerate(pages):
        if index:
            story.append(PageBreak())
        lines = page.splitlines()
        position = 0
        widths = None
        while position < len(lines):
            line = lines[position].strip()
            if not line or line.startswith('<!-- ') and not line.startswith('<!-- widths'):
                position += 1
                continue
            if line.startswith('<!-- widths:'):
                widths = [float(v) for v in re.findall(r'[\d.]+', line)]
                position += 1
                continue
            if line.startswith('|'):
                rows, position = parse_table(lines, position, st)
                table = build_table(rows, widths, usable, st)
                widths = None
                caption = story.pop() if story and getattr(story[-1], 'style', None) is st['table_caption'] else None
                block = [caption, table, Spacer(1, 5)] if caption else [table, Spacer(1, 5)]
                story.append(KeepTogether(block))
                continue
            images = re.findall(r'!\[(.*?)\]\((.*?)\)', line)
            if images:
                if len(images) == 1:
                    caption, path = images[0]
                    flowable = image_flowable(path, usable * (0.8 if 'fig6' in path else 1.0), drawings)
                    story.append(KeepTogether([flowable, Paragraph(rich(caption), st['caption'])]))
                else:
                    width = usable * 0.47
                    cells = [[image_flowable(path, width, drawings) for _, path in images],
                             [Paragraph(rich(c), st['caption']) for c, _ in images]]
                    grid = Table(cells, colWidths=[usable / len(images)] * len(images), hAlign='LEFT')
                    grid.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'),
                                              ('LEFTPADDING', (0, 0), (-1, -1), 0),
                                              ('RIGHTPADDING', (0, 0), (-1, -1), 4)]))
                    story.append(KeepTogether([grid]))
                position += 1
                continue
            if line.startswith('- '):
                story.append(Paragraph(rich(line[2:]), st['bullet'], bulletText='\u2022'))
            elif line.startswith('### '):
                story.append(CondPageBreak(90))
                story.append(Paragraph(rich(line[4:]), st['sub']))
            elif line.startswith('## '):
                story.append(CondPageBreak(260))
                story.append(Paragraph(rich(line[3:]), st['section']))
            elif line.startswith('# '):
                story.append(Paragraph(rich(line[2:]), st['title']))
            elif line.startswith('Table ') and re.match(r'Table \d+\.', line):
                story.append(Paragraph(rich(line), st['table_caption']))
            elif line.startswith('*') and line.endswith('*') and not line.startswith('**'):
                story.append(Paragraph(rich(line.strip('*')), st['caption']))
            else:
                style = st['body_next'] if line.endswith(':') else st['body']
                story.append(Paragraph(rich(line), style))
            position += 1
    return story


def main():
    if not SOURCE.is_file():
        raise SystemExit(f"Report text file is missing: {SOURCE}")
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--team', metavar='FILE', help='text file with the team line, PDF only')
    args = parser.parse_args()
    team = None
    if args.team:
        team = pathlib.Path(args.team).read_text(encoding='utf-8').strip()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(OUTPUT), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=60, bottomMargin=56,
                            title='TenderAI final project report', author='TenderAI project team')
    usable = doc.width - 12  # SimpleDocTemplate frames keep 6 pt padding per side
    story = story_from_markdown(SOURCE.read_text(encoding='utf-8'), team, usable)

    def decorate(canvas, document):
        width, height = A4
        canvas.setStrokeColor(RULE)
        canvas.line(MARGIN, height - 40, width - MARGIN, height - 40)
        canvas.setFont(FONT + '-Bold', 8)
        canvas.setFillColor(BLUE)
        canvas.drawString(MARGIN, height - 32, 'TENDERAI  /  GENERATIVE AI FINAL PROJECT')
        canvas.setFont(FONT, 8)
        canvas.setFillColor(INK)
        canvas.drawRightString(width - MARGIN, height - 32, 'December 2026')
        canvas.line(MARGIN, 40, width - MARGIN, 40)
        canvas.drawString(MARGIN, 28, 'TenderAI final project report')
        canvas.drawRightString(width - MARGIN, 28, f'Page {document.page}')

    doc.build(story, onFirstPage=decorate, onLaterPages=decorate)
    print(OUTPUT)


if __name__ == '__main__':
    main()

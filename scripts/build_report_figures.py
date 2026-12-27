"""Draw the figures used in the local submission report text as reportlab vector drawings.

Every number is read from a saved JSON file in results/. The architecture figure
follows the three lanes of _architecture_svg() in app/results_page.py.

figure_drawings() returns the drawings; main() also writes them to docs/figures
as SVG. scripts/build_submission_report.py embeds the same drawings in the PDF.

Run with a Python that has reportlab installed:
    python scripts/build_report_figures.py
"""
import json
import math
import pathlib

from reportlab.graphics import renderSVG
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/figures'

BLUE = '#005A70'
GRAY = '#73828D'
LIGHT = '#9BC8CE'
RED = '#B3403A'
INK = '#1B2B36'
PALE = '#D6DEE2'
WHITE = '#FFFFFF'
FONT = 'Helvetica'


def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def _colour_objects(node):
    """Turn hex strings in a drawing tree into reportlab colour objects."""
    for attr in ('fillColor', 'strokeColor'):
        value = getattr(node, attr, None)
        if isinstance(value, str):
            setattr(node, attr, colors.HexColor(value))
    for child in getattr(node, 'contents', []):
        _colour_objects(child)
    return node


def text(d, x, y, s, size=9, anchor='start', color=INK, bold=False):
    font = FONT + ('-Bold' if bold else '')
    d.add(String(x, y, s, fontName=font, fontSize=size, fillColor=color, textAnchor=anchor))


def arrow_head(d, x, y, direction):
    """Small filled head at (x, y); direction is 'right', 'left', 'up' or 'down'."""
    s = 4.5
    pts = {
        'right': [x - s, y - s * 0.6, x, y, x - s, y + s * 0.6],
        'left': [x + s, y - s * 0.6, x, y, x + s, y + s * 0.6],
        'up': [x - s * 0.6, y - s, x, y, x + s * 0.6, y - s],
        'down': [x - s * 0.6, y + s, x, y, x + s * 0.6, y + s],
    }[direction]
    d.add(Polygon(pts, fillColor=GRAY, strokeColor=GRAY))


# ----------------------------------------------------------------------------
# Figure 1: the three lanes of _architecture_svg(), same boxes, labels and order.
# Coordinates are the SVG coordinates of the app (viewBox 1004 x 390, y down).
# ----------------------------------------------------------------------------

def architecture():
    width_total, height_total = 1004, 390
    d = Drawing(width_total, height_total)

    def to_pdf_y(y_svg):
        return height_total - y_svg

    def node(x, y, w, h, label, edge):
        d.add(Rect(x, to_pdf_y(y + h), w, h, fillColor=colors.white,
                   strokeColor=edge, strokeWidth=2, rx=5, ry=5))
        lines = label.split('\n')
        for n, line in enumerate(lines):
            cy = y + h / 2 + 6 + (n - (len(lines) - 1) / 2) * 22
            text(d, x + w / 2, to_pdf_y(cy) - 6, line, size=18, anchor='middle', color=INK)

    def line(x1, y1, x2, y2):
        d.add(Line(x1, to_pdf_y(y1), x2, to_pdf_y(y2), strokeColor=GRAY, strokeWidth=2))

    gap = 24
    lanes = (
        ('Answer a question',
         ('PDF pages\nand chunks', ('MiniLM vectors\n(Chroma)', 'BM25'), 'Rank fusion',
          'Optional\nreranker', 'Qwen with\nfull pages', 'Check\ncitations'),
         {1, 3, 4}, 0),
        ('Extract a requirement',
         ('Source passage', 'Qwen with LoRA', 'Check format', 'Draft for review'), {1}, 1),
        ('Compare company facts',
         ('TED notices', 'SQLite records +\ncompany facts', 'Check facts\nwith rules',
          'Compare scenarios'), set(), 2),
    )
    for title, labels, blue_cols, index in lanes:
        y = 34 + index * 116 + (54 if index else 0)
        center = y + (58 if not index else 31)
        count = len(labels)
        box_w = (1000 - (count - 1) * gap) / count
        text(d, 2, to_pdf_y(y - 11), title, size=18, bold=True, color=INK)
        previous = None
        for col, label in enumerate(labels):
            x = 2 + col * (box_w + gap)
            edge = BLUE if col in blue_cols else GRAY
            if isinstance(label, tuple):
                node(x, y, box_w, 62, label[0], edge)
                node(x, y + 72, box_w, 44, label[1], GRAY)
                top_mid, bottom_mid = (y + 31), (y + 94)
                if previous is not None:
                    line(previous[0] + previous[1], center, x - 6, top_mid)
                    line(previous[0] + previous[1], center, x - 6, bottom_mid)
                    arrow_head(d, x - 6, to_pdf_y(top_mid), 'right')
                    arrow_head(d, x - 6, to_pdf_y(bottom_mid), 'right')
                previous = (x, box_w, 'fan')
                # remember the tuple for the next fan-in
                previous = (x, box_w, 'fan', top_mid, bottom_mid)
            else:
                node(x, center - 31, box_w, 62, label, edge)
                if previous is not None:
                    if previous[2] == 'fan':
                        px, pw, _, top_mid, bottom_mid = previous
                        line(px + pw, top_mid, x - 6, center)
                        line(px + pw, bottom_mid, x - 6, center)
                        arrow_head(d, x - 6, to_pdf_y(center), 'right')
                    else:
                        line(previous[0] + previous[1], center, x - 6, center)
                        arrow_head(d, x - 6, to_pdf_y(center), 'right')
                previous = (x, box_w, 'plain')
    return d


# ----------------------------------------------------------------------------
# Figure 2: the seven app-settings configurations (results/retrieval/app_settings.json).
# ----------------------------------------------------------------------------

RETRIEVAL_ROWS = [
    ('Dense, fixed chunks', 'dense_fixed'),
    ('Dense, section chunks', 'dense_section'),
    ('Hybrid, fixed chunks', 'hybrid_fixed'),
    ('+ parent page', 'hybrid_parent'),
    ('+ criterion focus', 'focus_no_reranker'),
    ('+ reranker alone', 'reranker_replaces_order'),
    ('+ reranker fused (app)', 'app_default_fused'),
]


def retrieval(data):
    d = Drawing(480, 190)
    left, top, scale = 140, 140, 330
    text(d, 0, 182, 'Recall@5 and MRR@5 on 19 retrieval questions (higher is better)', size=9, bold=True)
    d.add(Rect(0, 164, 8, 7, fillColor=BLUE, strokeColor=None))
    text(d, 12, 165, 'Recall@5', size=7.5)
    d.add(Rect(70, 164, 8, 7, fillColor=LIGHT, strokeColor=None))
    text(d, 82, 165, 'MRR@5', size=7.5)
    for i, (label, key) in enumerate(RETRIEVAL_ROWS):
        y = top - i * 17
        text(d, left - 6, y - 1, label, size=8, anchor='end')
        for j, (metric, colour) in enumerate((('recall@5', BLUE), ('mrr@5', LIGHT))):
            value = data[key][metric]
            bar_y = y + 7 - j * 7
            d.add(Rect(left, bar_y - 6, value * scale, 6, fillColor=colour, strokeColor=None))
            text(d, left + value * scale + 3, bar_y - 5, f'{value:.3f}', size=6.5)
    d.add(Line(left, 30, left, top + 14, strokeColor=INK, strokeWidth=0.8))
    for tick in (0, 0.25, 0.5, 0.75, 1.0):
        x = left + tick * scale
        d.add(Line(x, 27, x, 30, strokeColor=INK, strokeWidth=0.6))
        text(d, x, 16, f'{tick:.2f}', size=7, anchor='middle')
    return d


# ----------------------------------------------------------------------------
# Figure 3: answer grades for each pipeline version, every segment printed.
# ----------------------------------------------------------------------------

def quality(versions):
    d = Drawing(480, 232)
    text(d, 0, 220, 'Answers to 100 questions by pipeline version (provisional grades)', size=9, bold=True)
    colours = [BLUE, LIGHT, RED, PALE]
    names = ('Fully correct', 'Partly correct', 'Wrong', 'Not answered')
    keys = ('F', 'P', 'W', 'N')
    left, scale, top = 150, 320, 186
    for i, v in enumerate(versions):
        y = top - i * 26
        text(d, left - 6, y - 2, v['name'], size=8, anchor='end')
        x = left
        for key, colour in zip(keys, colours):
            w = v[key] / 100 * scale
            d.add(Rect(x, y - 6, w, 14, fillColor=colour, strokeColor=WHITE, strokeWidth=0.5))
            ink = WHITE if key in ('F', 'W') else INK
            text(d, x + w / 2, y - 2, str(v[key]), size=7.5, anchor='middle', color=ink)
            x += w
    d.add(Line(left, 40, left, top + 16, strokeColor=INK, strokeWidth=0.8))
    for tick in (0, 25, 50, 75, 100):
        x = left + tick / 100 * scale
        d.add(Line(x, 37, x, 40, strokeColor=INK, strokeWidth=0.6))
        text(d, x, 26, str(tick), size=7, anchor='middle')
    lx = 150
    for name, colour in zip(names, colours):
        d.add(Rect(lx, 204, 7, 6, fillColor=colour, strokeColor=None))
        text(d, lx + 10, 204, name, size=7)
        lx += 80
    return d


# ----------------------------------------------------------------------------
# Figure 4: fine-tuning comparison (left) and loss curves (right), aligned.
# ----------------------------------------------------------------------------

FT_LABELS = ('Base model', 'Fine-tuned model', '+ evidence step', '+ evidence step and enforced format')


def finetuning(summary, history):
    d = Drawing(480, 250)
    paired, method, other = summary['paired_real_development'], summary['method_f'], summary['other_methods']
    values = (paired['base']['core_f1'], paired['fine_tuned']['core_f1'], other['E'], method['core_f1'])
    colours = (GRAY, GRAY, GRAY, BLUE)
    plot_base, plot_top = 52, 210           # shared by both plots
    scale = (plot_top - plot_base) / 100.0

    text(d, 0, 236, 'Core condition F1, same 22 excerpts (%)', size=9, bold=True)
    text(d, 300, 236, 'Training and validation loss (log scale)', size=9, bold=True)

    for i, (label, value, colour) in enumerate(zip(FT_LABELS, values, colours)):
        x = 26 + i * 64
        h = value * scale
        d.add(Rect(x, plot_base, 40, h, fillColor=colour, strokeColor=None))
        text(d, x + 20, plot_base + h + 4, f'{value:.1f}', size=8, anchor='middle', bold=True)
        for n, part in enumerate(label.replace('evidence step and enforced format', 'evidence step +\nenforced format').split('\n')):
            text(d, x + 20, plot_base - 12 - n * 8, part, size=6.5, anchor='middle')
    d.add(Line(20, plot_base, 20, plot_top, strokeColor=INK, strokeWidth=0.8))
    for tick in (0, 25, 50, 75, 100):
        y = plot_base + tick * scale
        d.add(Line(17, y, 20, y, strokeColor=INK, strokeWidth=0.6))
        text(d, 15, y - 3, str(tick), size=6.5, anchor='end')

    # Loss plot with the same baseline and top as the bar plot.
    ox, w = 300, 160
    oy, h = plot_base, plot_top - plot_base
    train = [(r['step'], max(r['loss'], 1e-4)) for r in history if 'loss' in r]
    valid = [(r['step'], max(r['eval_loss'], 1e-4)) for r in history if 'eval_loss' in r]
    max_step = 510
    lo, hi = -4.0, 0.0

    def px(step):
        return ox + step / max_step * w

    def py(loss):
        return oy + (math.log10(loss) - lo) / (hi - lo) * h

    d.add(Line(ox, oy, ox, oy + h, strokeColor=INK, strokeWidth=0.8))
    d.add(Line(ox, oy, ox + w, oy, strokeColor=INK, strokeWidth=0.8))
    for exp in (-4, -3, -2, -1, 0):
        y = py(10 ** exp)
        d.add(Line(ox - 3, y, ox, y, strokeColor=INK, strokeWidth=0.6))
        text(d, ox - 5, y - 3, f'{10 ** exp:g}', size=6.5, anchor='end')
    for step in (0, 100, 200, 300, 400, 500):
        x = px(step)
        d.add(Line(x, oy - 3, x, oy, strokeColor=INK, strokeWidth=0.6))
        text(d, x, oy - 12, str(step), size=6.5, anchor='middle')
    text(d, ox + w / 2, oy - 24, 'Training step', size=7, anchor='middle')
    for series, colour in ((train, GRAY), (valid, BLUE)):
        pts = [(px(s), py(v)) for s, v in series]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            d.add(Line(x1, y1, x2, y2, strokeColor=colour, strokeWidth=1.1))
    best = min(valid, key=lambda p: p[1])
    bx, by = px(best[0]), py(best[1])
    d.add(Rect(bx - 2.5, by - 2.5, 5, 5, fillColor=RED, strokeColor=None))
    label = f'Best at step {best[0]}'
    label_y = py(0.05)
    d.add(Line(bx, by + 3, bx, label_y - 2, strokeColor=RED, strokeWidth=0.6))
    text(d, bx, label_y, label, size=7, anchor='middle', color=RED)
    d.add(Rect(ox + 6, oy + h - 10, 8, 6, fillColor=GRAY, strokeColor=None))
    text(d, ox + 17, oy + h - 9, 'training', size=7)
    d.add(Rect(ox + 6, oy + h - 22, 8, 6, fillColor=BLUE, strokeColor=None))
    text(d, ox + 17, oy + h - 21, 'validation', size=7)
    return d


def figure_drawings():
    """Return {file name: Drawing} for every chart in the report."""
    retrieval_data = {row['id']: row for row in load('results/retrieval/app_settings.json')['rows']}
    qa = load('results/qa/summary.json')['progression']['versions']
    summary = load('results/v5/summary.json')
    history = load('results/v5/training_history.json')
    drawings = {
        'fig1_architecture.svg': architecture(),
        'fig2_retrieval.svg': retrieval(retrieval_data),
        'fig3_answer_quality.svg': quality([{k: v[k] for k in ('name', 'F', 'P', 'W', 'N')} for v in qa]),
        'fig4_finetuning.svg': finetuning(summary, history),
    }
    return {name: _colour_objects(drawing) for name, drawing in drawings.items()}


def save(drawing, name):
    OUT.mkdir(parents=True, exist_ok=True)
    renderSVG.drawToFile(drawing, str(OUT / name))
    print(OUT / name)


def main():
    for name, drawing in figure_drawings().items():
        save(drawing, name)


if __name__ == '__main__':
    main()

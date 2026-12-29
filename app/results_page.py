"""Presentation pages. The only inputs are saved records and public source files."""
from __future__ import annotations
from app.presentation_mode import show_details

from collections import Counter
from html import escape
import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from app.theme import details, finding, page_header, table

ROOT = Path(__file__).resolve().parents[1]
BLUE = "#005A70"
GRAY = "#73828D"
INK = "#1B2B36"
RED = "#B3403A"
RAG = "results/run2/rag/"
APP = "results/retrieval/app_settings.json"
APP_CASES = "results/retrieval/app_settings_per_case.jsonl"
NO_RERANKER, RERANKER_ALONE, FUSED = "focus_no_reranker", "reranker_replaces_order", "app_default_fused"
CASES = "data/eval/eval_cases.jsonl"
RUN = "results/run2/README.md"
ARCH = "docs/TECHNICAL_ARCHITECTURE.md"
SCOPE = "hybrid_parent_fixed_scoped"
RERANK = "hybrid_parent_rerank_fixed"
PARENT = "hybrid_parent_fixed"
FACTS = "results/presentation.json"
SUMMARY = "results/v5/summary.json"
EXAMPLE_IDS = ("demo-02", "ec_f1", "euspa_t5", "T20-024")
GOOD_OUTCOMES = ("Correct", "Fixed by tuning", "Safe refusal")
FAILED_OUTCOMES = ("Wrong passage", "Missing option", "Unsupported", "Wrong refusal")
HELDOUT = "results/heldout/summary.json"


@st.cache_data(show_spinner=False)
def _read(path: Path):
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".jsonl":
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    if path.suffix == ".json":
        return json.loads(text)
    return text


def _load(path, label):
    try:
        value = _read(ROOT / path)
        if path.endswith("retrieval_summary.json"):
            required = ("dense_fixed", "dense_section", "hybrid_fixed", PARENT, RERANK,
                        "hybrid_parent_rerank_section", SCOPE, RERANK + "_scoped")
            fields = ("recall@1", "recall@5", "mrr@5", "seconds_per_query", "n")
            if any(key not in value or any(field not in value[key] for field in fields)
                   for key in required):
                raise ValueError("Missing retrieval fields")
        elif path.endswith("generation_rescored.json"):
            if not isinstance(value, list) or not all(
                isinstance(r, dict) and isinstance(r.get("scores"), dict) for r in value
            ):
                raise ValueError("Missing prompt scores")
        elif path == SUMMARY:
            if not isinstance(value, dict) or any(
                key not in value for key in ("training", "paired_real_development", "method_f",
                                             "other_methods", "retraining")
            ):
                raise ValueError("Missing extraction results")
        return value
    except (OSError, ValueError, TypeError) as exc:
        st.info(f"{label} is unavailable: {type(exc).__name__}.")
        return None


def _sources(*paths):
    """Source captions. Call inside a Details expander."""
    for path in paths:
        st.caption(path)


def _heldout():
    """Held-out test summary. Returns None when the file is missing, and the page then shows nothing."""
    try:
        return _read(ROOT / HELDOUT)
    except (OSError, ValueError):
        return None


def _legend(entries):
    items = "".join(
        f'<span style="display:inline-flex;align-items:center;gap:7px">'
        f'<span style="width:15px;height:15px;background:{color};display:inline-block"></span>'
        f'{escape(label)}</span>' for label, color in entries
    )
    st.html(f'<div style="display:flex;flex-wrap:wrap;gap:22px;font-size:16px">{items}</div>')


def _bar_chart(data, x_title=None, *, percent=False, series=()):
    """Use a common scale and the same position for each bar and its value."""
    value_format = (".1%" if series else ".2%") if percent else ".3f"
    labels = list(dict.fromkeys(row["label"] for row in data))
    x = alt.X("value:Q", title=x_title, scale=alt.Scale(domain=[0, 1]),
              axis=alt.Axis(values=[0, .25, .5, .75, 1], format=".0%" if percent else ".2~f",
                            labelFontSize=16, titleFontSize=16, grid=True))
    y = alt.Y("label:N", title=None, sort=labels,
              axis=alt.Axis(labelColor=INK, labelFontSize=19, labelLimit=560, grid=False),
              scale=alt.Scale(paddingInner=.5 if series else .4))
    chart = alt.Chart(pd.DataFrame(data)).encode(x=x, y=y)
    # Bars are about 30 px high, with a clear gap between bars and between groups.
    height = alt.Step(48)
    if series:
        chart = chart.encode(yOffset=alt.YOffset("series:N", sort=list(series),
                                                scale=alt.Scale(paddingInner=.14)))
        height = alt.Step(36, **{"for": "offset"})
    color = alt.Color("chosen:N", scale=alt.Scale(domain=[False, True], range=[GRAY, BLUE]),
                      legend=None)
    tooltip = ["label:N"] + (["series:N"] if series else [])
    bars = chart.mark_bar(cornerRadiusEnd=3, size=alt.Undefined if series else 30).encode(
        color=color, tooltip=[*tooltip, alt.Tooltip("value:Q", format=value_format)])
    numbers = chart.mark_text(align="left", baseline="middle", dx=6, color=INK, fontSize=19).encode(
        text=alt.Text("value:Q", format=value_format))
    return (bars + numbers).properties(height=height, padding={"left": 0, "right": 12}).configure_view(
        stroke=None).configure_axis(domain=False, tickColor="#d9dde3", gridColor="#e7e9ed")


def _pairs(pairs, series, *, percent=False, chosen=1, x_title=None):
    _legend((name, BLUE if name == series[chosen] else GRAY) for name in series)
    rows = [dict(label=label, value=value, series=name, chosen=name == series[chosen])
            for label, *values in pairs for name, value in zip(series, values)]
    st.altair_chart(_bar_chart(rows, x_title, series=series, percent=percent), width="stretch")


def _problem_page():
    page_header(st, "TenderAI – AI-Powered Tender Intelligence", "")
    left, right = st.columns([.92, 1.08], gap="large")
    with left:
        st.subheader("The problem")
        st.markdown("- Public tender documents are long and complex.\n"
                    "- Important requirements are spread across multiple pages.\n"
                    "- Small companies struggle to identify the requirements they need to meet.")
    with right:
        st.subheader("Our Solution")
        st.markdown("- Discover public tenders through the TED API.\n"
                    "- Ask questions and receive answers with source citations.\n"
                    "- Extract structured tender requirements.\n"
                    "- Compare company profiles with tender requirements.")
    st.subheader("Business Value")
    st.write("Help companies identify missing capabilities and explore how potential investments "
             "could improve their ability to meet examined tender requirements.")
    st.write("A search engine only finds pages. Our language models also answer questions with sources "
             "and turn tender clauses into structured requirements.")
    st.caption("TenderAI does not decide eligibility or predict who will win.")
    if show_details():
        with details(st, "Details"):
            documents = _load("results/run2/documents.json", "Document list")
            notices = _load("data/samples/ted_notices.json", "Notice list")
            st.subheader("Three kinds of sources")
            if documents and notices:
                table(st, ("Source", "What we have", "What we use it for"), [
                    ("Official PDFs", f"{len(documents)} documents, {sum(r[2] for r in documents):,} pages",
                     "Find the wording and page of each condition."),
                    ("TED notices", f"{len(notices):,} saved notices plus live TED API search",
                     "Find a tender and select its procedure."),
                    ("Company profile and scenarios", "Entered by the user. The demo uses synthetic facts.",
                     "Compare current facts with a possible change."),
                ], widths=(26, 36, 38))
            _sources("docs/PRD.md", "results/run2/documents.json", "data/samples/ted_notices.json")


def _architecture_svg():
    """Dense and keyword search share a source and merge before reranking."""
    paths = (
        ("Answer a question", ("PDF pages\nand chunks", ("MiniLM vectors\n(Chroma)", "BM25"), "Rank fusion", "Reranker", "Qwen with\nfull pages", "Check\ncitations"), {1, 3, 4}),
        ("Extract a requirement", ("Source passage", "Qwen with LoRA", "Check format", "Draft for review"), {1}),
        ("Compare company facts", ("TED notices", "SQLite records +\ncompany facts", "Check facts\nwith rules", "Compare scenarios"), set()),
    )
    parts = []

    def node(x, y, width, height, label, color):
        parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="5" '
                     f'fill="#ffffff" stroke="{color}" stroke-width="2"/>')
        lines = label.split("\n")
        for n, line in enumerate(lines):
            cy = y + height / 2 + 6 + (n - (len(lines) - 1) / 2) * 22
            parts.append(f'<text text-anchor="middle" x="{x+width/2}" y="{cy}">{escape(line)}</text>')

    def arrow(x, start, end):
        bend = f' H{x-gap/2} V{end}' if start != end else ''
        parts.append(f'<path d="M{x-gap+2} {start}{bend} H{x-5}" stroke="{GRAY}" '
                     'fill="none" stroke-width="2" marker-end="url(#arrow)"/>')

    gap = 24
    for index, (title, labels, models) in enumerate(paths):
        y = 34 + index * 116 + (54 if index else 0)
        center = y + (58 if not index else 31)
        width = (1000 - (len(labels) - 1) * gap) / len(labels)
        parts.append(f'<text x="2" y="{y - 11}" font-weight="650">{title}</text>')
        for col, label in enumerate(labels):
            x = 2 + col * (width + gap)
            color = BLUE if col in models else GRAY
            if isinstance(label, tuple):
                node(x, y, width, 62, label[0], color)
                node(x, y + 72, width, 44, label[1], GRAY)
                for port, branch in ((center - 12, y + 31), (center + 12, y + 94)):
                    arrow(x, port, branch)
                    arrow(x + width + gap, branch, port)
            else:
                node(x, center - 31, width, 62, label, color)
                if col and not isinstance(labels[col - 1], tuple):
                    arrow(x, center, center)
    return (
        '<svg viewBox="0 0 1004 390" width="100%" role="img" aria-label="TenderAI architecture" '
        'xmlns="http://www.w3.org/2000/svg"><defs><marker id="arrow" markerWidth="5" '
        'markerHeight="5" refX="4" refY="2.5" orient="auto">'
        f'<path d="M0 0 L0 5 L5 2.5 Z" fill="{GRAY}"/></marker></defs>'
        f'<g font-family="Arial,sans-serif" font-size="18" fill="{INK}">{"".join(parts)}</g></svg>'
    )


def _architecture_page():
    page_header(st, "Architecture", "")
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("Data Sources")
        st.markdown("- **Documents** · 9 official PDFs containing 721 pages.\n"
                    "- **External API** · TED, with 300 saved notices and live search.\n"
                    "- **Structured database** · SQLite for tenders, requirements and company profiles.")
    with right:
        st.subheader("AI Pipeline")
        st.markdown("- **Embedding** · MiniLM converts text into searchable vectors stored in Chroma. "
                    "We chose MiniLM because it is small, runs quickly on a CPU and suits our English documents.\n"
                    "- **Retrieval** · Hybrid search, parent page retrieval and reranking.\n"
                    "- **Generation** · Qwen2.5-3B produces answers with source citations. "
                    "We chose Qwen2.5-3B because it fits on our 8 GB GPU in 4-bit and can be fine-tuned locally.\n"
                    "- **Fine-tuning** · A trained LoRA adapter extracts structured requirements.")
    _legend((("Model", BLUE), ("Rules, search and storage", GRAY)))
    st.markdown(_architecture_svg(), unsafe_allow_html=True)
    st.subheader("Decision Engine")
    st.write("Deterministic rules compare current and hypothetical company facts with examined tender requirements.")
    if show_details():
        with details(st, "Details"):
            st.subheader("Why these parts")
            f = _load(FACTS, "Model names")
            summary = _load(SUMMARY, "Training details")
            if f and summary:
                model = summary["training"]["base_model"].removesuffix("-Instruct")
                table(st, ("Part", "What we use", "Why", "Known weakness"), [
                    ("Embedding", f["embedding"], "Small and fast on a local CPU.",
                     "Weaker on Turkish text and long pages."),
                    ("Search", "BM25 + dense search with rank fusion", "Matches exact terms and similar wording.",
                     "Similar tenders can get mixed together."),
                    ("Storage", "SQLite + Chroma", "SQLite stores records. Chroma stores vectors for search.",
                     "The local database has no live sharing."),
                    ("Reranker", f"{f['reranker']}, fused with the search rank", "Checks each passage against the question.",
                     "Alone it ranked the first match lower. Fused, it is a second check that did not lower top-three recall."),
                    ("Language model", f"{model} in {f['bits']}-bit", "Fits on a local GPU with limited memory.",
                     "It can miss details or invent them."),
                    ("Fine-tuning", "LoRA adapter", "Teaches the model to extract structured requirements.",
                     "A valid format can still hide a missed condition."),
                    ("Decision engine", "Fixed rules", "Applies the same checks to current and proposed facts.",
                     "It cannot verify that a source is true."),
                ], widths=(17, 24, 29, 30))
            _sources(ARCH)


def _limitations_page():
    page_header(st, "Limitations", "Responsible AI and Future Improvements")
    st.markdown(
        "- **Prototype** · An academic demo. It gives no legal advice or eligibility decision.\n"
        "- **Small tests** · The test sets are small. Most were used during development; one small set used unused tenders.\n"
        "- **Team-checked grades** · An AI assistant proposed the answer grades and wrote the test on unused tenders. The team checked both.\n"
        "- **Small models** · They can miss conditions or invent facts.\n"
        "- **Check the source** · A person must check the source page before acting on a result.\n"
        "- **Privacy** · The models run locally. The demo uses public documents and synthetic company data."
    )
    st.subheader("Final Message")
    st.write("TenderAI demonstrates how advanced RAG, generative-model fine-tuning and structured data "
             "can be integrated into a practical tender intelligence application.")
    if show_details():
        with details(st, "Details"):
            table(st, ("Limit", "What it means"), [
                ("Prototype", "This is an academic prototype. It gives no legal advice, eligibility decision or prediction of winning."),
                ("Small tests", "Most test sets were used during development. One test used ten unused EU tenders."),
                ("Correct citations", "A correct citation can accompany a wrong answer."),
                ("Reranking and small models", "Reranking alone lowered the average ranking score. Fused with the search rank it helped 2 of 19 test questions, lost 1 and left top-three recall unchanged. Small models can miss alternatives or invent facts."),
                ("Privacy", "The demo runs locally with public documents and synthetic company data. It sends no company data to a cloud model."),
                ("Responsible use", "Missing facts stay Unknown. Fixed rules compare the facts. Check the source pages and review draft requirements before relying on them."),
            ], widths=(26, 74))
            _sources("docs/PRD.md", ARCH, RUN, "docs/validation/STAGE22-QA.md",
                     "docs/validation/FINE-TUNING-PAIRED-2026-12-19.md")


def _retrieval():
    return _load(RAG + "retrieval_summary.json", "Retrieval results")


def _sample(data):
    st.caption(f"{data['dense_fixed']['n']} questions with known correct pages. Recorded run 2, 13 December 2026. "
               "This small set cannot show how other tenders will rank.")


def _current_app(pairs):
    """One line with MRR@5 values from the current app settings (22 December 2026). pairs: (row id, label)."""
    app = _load(APP, "Current app settings")
    if app:
        rows = {r["id"]: r for r in app["rows"]}
        values = ", ".join(f"{label} {rows[key]['mrr@5']:.3f}" for key, label in pairs)
        st.write(f"**Current app, 22 December 2026, same questions** · MRR@5: {values}.")


def _rank_table(data, configurations, *, first=False):
    fields = ["recall@1"] if first else []
    fields.extend(["recall@5", "mrr@5", "seconds_per_query"])
    headers = ["Configuration"] + (["Recall@1"] if first else []) + ["Recall@5", "MRR@5", "Seconds/query"]
    table(st, headers, [[name, *(f"{data[key][field]:.3f}" for field in fields)]
                        for name, key in configurations])


def _chunking_tab():
    data, f = _retrieval(), _load(FACTS, "Chunk sizes")
    if not data or not f:
        return
    groups = [("Dense search", "dense_fixed", "dense_section"),
              ("Hybrid + page + reranking", RERANK, "hybrid_parent_rerank_section")]
    st.subheader("Comparing Two Chunking Strategies")
    st.write("Fixed-size chunks use 900 characters with 150-character overlap. "
             "Section-based chunks group paragraphs within a page, up to 900 characters, without overlap.")
    _, fixed, section = groups[1]
    _pairs([("First correct page ranks higher (MRR@5)", data[section]["mrr@5"], data[fixed]["mrr@5"]),
            ("More correct pages found (Recall@5)", data[section]["recall@5"], data[fixed]["recall@5"])],
           ("Sections", "Fixed chunks"), x_title="Higher is better")
    st.write("Section-based chunks ranked the first correct page higher, "
             "but fixed-size chunks found more correct pages.")
    st.write("We selected fixed-size chunking because it retrieved more relevant evidence pages "
             "in the earlier full-pipeline experiment.")
    _current_app([("dense_fixed", "dense, fixed chunks"), ("dense_section", "dense, section chunks")])
    _sample(data)
    if show_details():
        with details(st, "Details"):
            finding(st, f"Fixed chunks of {f['fixed']} characters overlap by {f['overlap']}. "
                    f"Sections follow paragraphs up to {f['section']} characters.",
                    "Sections won on rank in both searches. Fixed chunks found more correct pages in the top five.",
                    "We kept fixed chunks for better recall and overlap at the edges. You can still select sections.")
            st.markdown("**Dense search and hybrid search, all chunk types**")
            table(st, ("Search", "Chunk type", "Chunks", "MRR@5", "Recall@5"), [
                (name, kind.title(), f"{f['chunks'][kind]:,}", f"{data[key]['mrr@5']:.3f}",
                 f"{data[key]['recall@5']:.3f}") for name, fixed_key, section_key in groups
                for kind, key in (("fixed", fixed_key), ("section", section_key))
            ])
            st.write("**Trade-off** · We tested the final hybrid search with a procedure filter only on fixed chunks.")
            _sources(RAG + "retrieval_summary.json", RUN, "core/ingestion/pipeline.py", "app/flow_page.py")


def _document_names(documents):
    names = {}
    for row in documents:
        tokens = Path(row["path"]).stem.split("_")
        name = tokens[0]
        if name == "EuroHPC":
            name += " administrative" if tokens[-1] == "admin" else " technical"
        names[row["sha256"][:12]] = name
    return names


def _app_moves(cases):
    """Questions whose MRR@5 rose, fell or stayed the same when the fused reranker was added."""
    by_case = {(r["config"], r["id"]): r for r in cases}
    up, down, same = [], [], []
    for qid in dict.fromkeys(r["id"] for r in cases if r["config"] == NO_RERANKER):
        delta = by_case[FUSED, qid]["mrr@5"] - by_case[NO_RERANKER, qid]["mrr@5"]
        (up if delta > 0 else down if delta < 0 else same).append(qid)
    return up, down, same


def _app_examples(cases, examples=("D05", "D10")):
    """One improved and one worsened question, with the pages before and after fusion."""
    docs = _load("docs/SOURCE_DOCUMENTS.json", "Document names")
    if not docs:
        return
    names = _document_names(docs)
    by_case = {(r["config"], r["id"]): r for r in cases}
    for qid, outcome in zip(examples, ("Improved", "Worsened")):
        before, after = by_case[NO_RERANKER, qid], by_case[FUSED, qid]
        gold = [tuple(page) for page in before["gold"]]

        def page_label(page):
            match = " · Correct" if tuple(page) in gold else ""
            return f"{names.get(page[0], page[0])} p. {page[1]}{match}"

        st.write(f"**{outcome}: {qid}** · {before['question']}")
        pairs = [[rank, page_label(a), page_label(b)]
                 for rank, (a, b) in enumerate(zip(before["pages"], after["pages"]), 1)]
        table(st, ("Rank", f"No reranker · MRR@5 {before['mrr@5']:.2f}", f"Fused · MRR@5 {after['mrr@5']:.2f}"),
              pairs, widths=(10, 45, 45), highlight=[page_label(page) for page in gold])
        if any(page in before["pages"] and page not in after["pages"] for page in gold):
            st.caption("The correct page left the top five after fusion.")


def _reranking_tab():
    app, cases = _load(APP, "App search settings"), _load(APP_CASES, "Question rankings")
    if not app or not cases:
        return
    rows = {row["id"]: row for row in app["rows"]}
    up, down, same = _app_moves(cases)
    st.subheader("Evaluating Cross-Encoder Reranking")
    choices = ((NO_RERANKER, "No reranker"), (RERANKER_ALONE, "Reranker alone"), (FUSED, "Fused, app default"))
    st.altair_chart(_bar_chart([dict(label=name, value=rows[key]["mrr@5"], chosen=key == FUSED)
                                for key, name in choices], "MRR@5 (higher is better)"), width="stretch")
    st.write(f"We tested search results with and without a cross-encoder. Reranking alone reduced MRR@5 "
             f"from {rows[NO_RERANKER]['mrr@5']:.3f} to {rows[RERANKER_ALONE]['mrr@5']:.3f}.")
    st.write(f"Rank fusion achieved {rows[FUSED]['mrr@5']:.3f} MRR@5 and preserved Recall@3 at "
             f"{rows[FUSED]['recall@3']:.1%}. It helped {len(up)} questions and worsened {len(down)}.")
    st.write("We retained fused reranking as an additional relevance check, with mixed experimental results.")
    st.caption(f"{app['questions']} questions with known correct pages, used while improving the search. "
               "This small set cannot show how other tenders will rank.")
    if show_details():
        with details(st, "Details"):
            finding(st, "A cross-encoder scores each candidate page against the question. We compared it alone and "
                        "fused with the search rank (reciprocal rank fusion, k=60).",
                    f"Fused: {len(up)} questions improved, {len(down)} got worse and {len(same)} stayed the same. "
                    f"Top-five recall: {rows[NO_RERANKER]['recall@5']:.3f} without the reranker, "
                    f"{rows[FUSED]['recall@5']:.3f} with it.",
                    "The app uses the fused order. The sample is 19 questions used during development, so treat the "
                    "result as a small check, not as proof of better ranking.")
            table(st, ("Configuration", "Recall@3", "Recall@5", "MRR@5", "Median seconds"), [
                (name, f"{rows[key]['recall@3']:.3f}", f"{rows[key]['recall@5']:.3f}",
                 f"{rows[key]['mrr@5']:.3f}", f"{rows[key]['median_seconds']:.2f}")
                for key, name in choices])
            st.markdown("**Questions whose order changed**")
            _app_examples(cases)
            st.markdown("**Other rerankers tried**")
            tried = app["tried_models"]
            table(st, ("Reranker", "How it was used", "Recall@3", "Recall@5", "MRR@5", "Median seconds"), [
                (r["model"], r["row"], f"{r['recall@3']:.3f}", f"{r['recall@5']:.3f}", f"{r['mrr@5']:.3f}",
                 f"{r['median_seconds']:.2f}") for r in tried["rows"]])
            st.caption(f"Checked on the same questions ({tried['model_checked_on']}, {tried['device']}), revision "
                       f"{tried['rows'][0]['revision'][:7]}. The app does not run these models.")
            data = _retrieval()
            if data:
                st.markdown("**Earlier run, 13 December 2026 (before the current search code)**")
                _rank_table(data, [(f"No filter · {step}", key) for step, key in (("Before", PARENT), ("After", RERANK))])
            _sources(APP, APP_CASES, RAG + "retrieval_summary.json", RAG + "retrieval_per_case.jsonl",
                     "scripts/run_app_retrieval_eval.py", "core/retrieval/search.py", "docs/SOURCE_DOCUMENTS.json")


def _retrieval_tab():
    data = _retrieval()
    if not data:
        return
    st.subheader("Improving Document Retrieval")
    st.markdown("- Hybrid search combines semantic similarity with exact keyword matching.\n"
                "- Parent page retrieval provides additional context to the language model.\n"
                "- Procedure filtering helps keep evidence within the selected tender.")
    st.write("Tender clauses contain exact codes, amounts and certificate names, so keyword matching matters. "
             "A condition and its exceptions can also be on different parts of the same page.")
    configs = [("Dense search", "dense_fixed"), ("+ Hybrid search", "hybrid_fixed"),
               ("+ Parent page context", PARENT), ("+ Procedure filter", SCOPE)]
    st.altair_chart(_bar_chart([dict(label=name, value=data[key]["mrr@5"], chosen=key == SCOPE)
                                for name, key in configs], "MRR@5 (higher is better)"), width="stretch")
    st.write("We use hybrid search with full pages and a procedure filter.")
    app = _load(APP, "Current app settings")
    if app:
        rows = {r["id"]: r for r in app["rows"]}
        st.write(f"**Final app settings** · Recall@3 increased from {rows['dense_fixed']['recall@3']:.1%} "
                 f"to {rows[FUSED]['recall@3']:.1%} on {app['questions']} development questions.")
    st.write("The chart shows the earlier Run 2 MRR@5 comparison.")
    _current_app([(NO_RERANKER, "hybrid + parent page + criterion focus, no reranker")])
    _sample(data)
    if show_details():
        with details(st, "Details"):
            finding(st, "Dense search finds similar wording. We added BM25 for exact terms and numbers, then full pages and a procedure filter.",
                    "Hybrid search improved rank. Full pages kept the same order but gave the model conditions split across chunks.",
                    "Use hybrid search with full pages and a filter. Similar wording in another tender can lead to a wrong answer.")
            _rank_table(data, configs, first=True)
            predictions = _load(RAG + "generation_predictions.jsonl", "Recorded answers")
            if predictions:
                wrong = next(r for r in predictions if r["config"] == RERANK and r["id"] == "D02"
                             and r["prompt"] == "advanced")
                st.write(f"**{wrong['id']} · EuroHPC turnover** · Without the filter, the model used another tender’s "
                         f"{wrong['answer']}. This example used a reranked list.")
            _sources(RAG + "retrieval_summary.json", RAG + "generation_predictions.jsonl", RUN)


def _prompt_values(data, config=SCOPE):
    values = {}
    for prompt in ("baseline", "advanced"):
        records = [r["scores"] for r in data if r["config"] == config and r["prompt"] == prompt]
        cited = [r["cites_gold_page"] for r in records if r.get("cites_gold_page") is not None]
        if not cited:
            return None
        correct = sum(bool(value) for value in cited)
        unsupported = sum(bool(r["has_unsupported_citation"]) for r in records)
        values[prompt] = dict(cites=correct / len(cited), cites_count=correct, cites_n=len(cited),
                              unsupported=unsupported / len(records), unsupported_count=unsupported,
                              unsupported_n=len(records))
    return values


def _prompt_example():
    predictions = _load(RAG + "generation_predictions.jsonl", "Answer examples")
    cases = _load(CASES, "Question references")
    if not predictions or not cases:
        return
    case = next(c for c in cases if c["id"] == "D05")
    outputs = {r["prompt"]: r for r in predictions if r["id"] == case["id"] and r["config"] == SCOPE}
    page = case["evidence"][0]
    st.subheader("The same question with a procedure filter")
    st.write(f"**{case['id']}** · {case['question']}")
    table(st, ("Prompt", "Recorded answer excerpt", "Pages cited"), [
        (prompt.title(), row["answer"].split(". ")[0].split(".\n")[0],
         ", ".join(str(p) for _, p in row["citations"]) or "None")
        for prompt, row in outputs.items()
    ], widths=(16, 67, 17))
    st.write(f"The reference is {page['document'].split('_')[0]} p. {page['page']}. "
             "The advanced answer cited it but left out the conditions.")


def _prompts_tab():
    data, facts = _load(RAG + "generation_rescored.json", "Prompt scores"), _load(FACTS, "Coverage")
    if not data or not facts:
        return
    scoped, reranked = _prompt_values(data), _prompt_values(data, RERANK)
    if not scoped or not reranked:
        st.info("The prompt comparison is unavailable.")
        return
    st.subheader("Improving Answer Reliability")
    _pairs([(name, scoped["baseline"][key], scoped["advanced"][key])
            for name, key in (("Correct page cited · higher is better", "cites"),
                              ("Unsupported citation · lower is better", "unsupported"))],
           ("Baseline", "Advanced"), percent=True)
    st.write("The advanced prompt treats documents only as evidence, says “Insufficient evidence” when needed "
             "and returns the answer with citations in JSON.")
    st.write("We evaluated baseline and advanced prompts on the same 20 questions per setup. "
             "The advanced prompt improved citation performance, while answer coverage decreased.")
    st.write("We prioritize transparent, source-grounded answers.")
    n = scoped["baseline"]
    st.caption(f"{n['unsupported_n']} questions per setup, {n['cites_n']} with a known page. "
               "Word overlap estimates coverage and cannot establish correctness.")
    if show_details():
        with details(st, "Details"):
            finding(st, "We gave both prompts the same questions and search results. The chart shows the procedure filter.",
                    "Both searches produced better citations with the advanced prompt. Their answers shared fewer words with the expected points.",
                    "Use the advanced prompt for traceable answers. Check the wording too, since a correct page can hide a missing condition.")
            table(st, ("Search", "Prompt", "Correct page", "Unsupported citation", "Point coverage"), [
                (name, p.title(), f"{r['cites_count']}/{r['cites_n']}", f"{r['unsupported_count']}/{r['unsupported_n']}",
                 f"{facts['coverage'][key][p]:.3f}") for name, key, values in
                (("Procedure filter", "scoped", scoped), ("Reranked, no filter", "rerank", reranked))
                for p, r in values.items()
            ])
            left, right = st.columns(2, gap="large")
            with left:
                st.subheader("Current baseline rules")
                st.write(_load("prompts/baseline.txt", "Baseline prompt") or "")
            with right:
                st.subheader("What the advanced prompt adds")
                st.write("Treat documents as evidence only. Flag missing facts and answer “Insufficient evidence” when needed. "
                         "Keep scenarios separate from company facts. Never infer winners, eligibility or odds. "
                         "Cite each claim and return the answer, citations and uncertainty in JSON.")
            _prompt_example()
            _sources(RAG + "generation_rescored.json", RAG + "generation_predictions.jsonl", CASES, RUN,
                     "prompts/baseline.txt", "prompts/advanced.txt",
                     "The rules describe the current files. The historical run used saved prompts. "
                     "Point coverage uses the published token-overlap table. Citation counts use the corrected parser.")


def _loss_chart(history):
    rows = [dict(step=r["step"], loss=r[key], series=label)
            for r in history for key, label in (("loss", "Training"), ("eval_loss", "Validation"))
            if key in r]
    best = min((r for r in rows if r["series"] == "Validation"), key=lambda r: r["loss"])
    base = alt.Chart(pd.DataFrame(rows)).encode(
        x=alt.X("step:Q", title="Training step", axis=alt.Axis(labelFontSize=14, titleFontSize=15, grid=False)),
        y=alt.Y("loss:Q", title="Loss (log scale)", scale=alt.Scale(type="log"),
                axis=alt.Axis(labelFontSize=14, titleFontSize=15, format="~g", tickCount=5)))
    lines = base.mark_line(strokeWidth=2.5).encode(
        color=alt.Color("series:N", scale=alt.Scale(domain=["Training", "Validation"],
                                                     range=[GRAY, BLUE]), legend=None),
        tooltip=["series:N", "step:Q", "loss:Q"])
    selected = base.transform_filter((alt.datum.series == "Validation") & (alt.datum.step == best["step"]))
    point = selected.mark_point(size=140, filled=True, color=BLUE, stroke="white")
    label = selected.mark_text(text=f"Best at step {best['step']}", dy=-22, dx=-70, color=BLUE,
                               fontSize=16, fontWeight="bold")
    return (lines + point + label).properties(height=170).configure_view(stroke=None)


def _training_setup(t, n):
    st.subheader("Training setup")
    table(st, ("Setting", "Value"), [
        ("Base model", t["base_model"]),
        ("Adapter", f"{t['quantization']}, rank {t['rank']}, alpha {t['alpha']}, dropout {t['dropout']}"),
        ("Learning rate", f"{t['learning_rate']} with a {t['scheduler']} schedule"),
        ("Batch and duration", f"Batch size {t['batch']}, {t['accumulation']} accumulation steps, {t['epochs']} epochs"),
        ("Synthetic examples", f"{t['training_examples']:,} for training and {t['validation_examples']} for validation"),
        ("Training time and GPU", f"{round(t['seconds'] / 60)} min on an {t['gpu']} {t['gpu_gb']} GB"),
        ("Real examples", f"{n} excerpts, excluded from training but inspected during development"),
    ], widths=(29, 71))
    st.write(f"**Why this model** · We could load its local weights in {t['gpu_gb']} GB of GPU memory "
             "with low precision. That made local extraction practical.")


def _alternatives(data):
    methods, retrain = data["other_methods"], data["retraining"]
    st.subheader("Other methods we tried")
    table(st, ("Method", "What changed", "Core F1"), [
        ("Evidence first", "Find evidence, then extract without enforcing the output format.", f"{methods['E']:.2f}%"),
        ("Evidence reminder", "Ask the model to use only supported facts in the second step.", f"{methods['G']:.2f}%"),
        ("Reminder and format check", "Ask for supported facts and enforce the output format.", f"{methods['H']:.2f}%"),
        ("New model", f"Retrain with {retrain['models']} and different training data. Recall fell to "
         f"{retrain['recall'][0]:.2f}% and synthetic Core F1 fell from {retrain['synthetic'][0]:.2f}% "
         f"to {retrain['synthetic'][1]:.2f}%, so we kept the earlier model.", f"{retrain['core_f1'][0]:.2f}%"),
        ("More training", "Continue training the new model. The score on real excerpts fell.", f"{retrain['core_f1'][1]:.2f}%"),
    ], widths=(23, 63, 14))
    f = _load(FACTS, "Earlier model results")
    if f:
        st.subheader(f"Earlier small model ({f['small_model']})")
        table(st, ("Separate experiment", "Core F1"), [
            (name, f"{score:.1%}") for name, score in zip(
                ("Base model", f"{f['few_shot']} examples in the prompt", "Fine-tuned"), f["earlier"])
        ])


def _fine_tuning_tab():
    data = _load(SUMMARY, "Fine-tuning results")
    if not data:
        return
    paired, t, method = data["paired_real_development"], data["training"], data["method_f"]
    models = [("Base model", paired["base"]), ("Fine-tuned", paired["fine_tuned"]),
              ("Fine-tuned + two-step extraction", method)]
    st.subheader("Training a Domain-Specific Generative Model")
    st.altair_chart(_bar_chart([dict(label=name, value=model["core_f1"] / 100, chosen=model is method)
                                for name, model in models], percent=True), width="stretch")
    st.write("Core F1 balances correct extracted conditions against the required ones found. Higher is better.")
    history = _load("results/v5/training_history.json", "Training history")
    if history:
        st.markdown("**Training and validation loss** (lower is better)")
        _legend((("Training", GRAY), ("Validation", BLUE)))
        st.altair_chart(_loss_chart(history), width="stretch")
    st.write(f"Base model: {t['base_model']}. Method: {t['quantization']}. "
             f"Dataset: {t['training_examples']:,} training and {t['validation_examples']} validation examples, "
             f"all synthetic. Training: {t['epochs']} epochs on an {t['gpu']} {t['gpu_gb']} GB GPU.")
    st.write(f"Settings: LoRA rank {t['rank']}, learning rate {t['learning_rate']}, and batch size {t['batch']} "
             f"with {t['accumulation']} gradient accumulation steps.")
    st.write("The training examples were generated from templates. The real excerpts were not used for training.")
    st.write("Fine-tuning helps the model return structured requirements with the correct field, value, "
             "currency and period.")
    st.write(f"Fine-tuning raised Core F1 from {paired['base']['core_f1']:.2f}% to "
             f"{paired['fine_tuned']['core_f1']:.2f}% on {paired['n']} development excerpts. "
             f"Two-step extraction reached {method['core_f1']:.2f}%.")
    st.caption(f"{paired['n']} real excerpts, inspected during development.")
    heldout = _heldout()
    if heldout:
        core = {key: heldout["items"][key]["core_f1"] for key in ("base", "fine_tuned", "two_step_enforced")}
        st.write(f"On 36 clauses from unused tenders (same method): base {core['base']:.1%}, "
                 f"fine-tuned {core['fine_tuned']:.1%}, two-step {core['two_step_enforced']:.1%} Core F1.")
    if show_details():
        with details(st, "Details"):
            finding(st, "We compared the same model with and without a trained adapter, then changed how it extracts conditions.",
                    "Training improved the score. The next gain came from finding evidence first and enforcing the output format in a second step.",
                    "We chose the two-step method for its higher Core F1 and valid format. It uses the same trained adapter.")
            fields = ("core_f1", "precision", "recall", "exact_match", "schema_validity", "field_f1")
            table(st, ("Model", "Core F1", "Precision", "Recall", "Exact match", "Valid format", "Field F1"),
                  [(name, *(f"{model[key]:.2f}%" for key in fields)) for name, model in models], widths=(24, 12, 13, 12, 14, 14, 11))
            st.caption("Precision counts the share of extracted conditions that were right. Recall counts the share "
                       "of required conditions found. Field F1 checks which facts the model selected. Exact match requires "
                       "the whole extraction to agree with the reference. A valid format alone does not show whether the conditions are correct.")
            if history:
                st.caption("These examples are synthetic. Low loss does not prove accuracy on real tenders.")
            _training_setup(t, paired["n"])
            _alternatives(data)
            _sources("E: Evidence first · G: Evidence reminder · H: Reminder and format check · "
                     "V7-A: New model · V7-B: More training",
                     paired["source"], method["source"], t["source"], data["retraining"]["source"], RUN,
                     "results/v5/training_history.json · training_log.json, excluding the final reloaded checkpoint",
                     "training_spec.json · run_info.json · results/v5/summary.json",
                     f"Training loss {t['training_loss']:.7f}. Best validation loss {t['best_validation_loss']:.8f}.")


QA_COLORS = {"Fully correct": BLUE, "Partly correct": "#9BC8CE",
             "Wrong": "#B3403A", "Not answered": "#D6DEE2"}


def _qa_chart(data):
    versions = data["progression"]["versions"]
    total = data["progression"]["n"]
    order = [v["name"] for v in versions]
    rows = []
    for version in versions:
        offset = 0
        for label, field in zip(QA_COLORS, "FPWN"):
            count = version[field]
            rows.append(dict(version=version["name"], result=label, count=count,
                             start=offset, end=offset + count, middle=offset + count / 2,
                             ink="#FFFFFF" if field in ("F", "W") else INK))
            offset += count
    scale = alt.Scale(domain=[-.48 * total, total])
    y = alt.Y("version:N", sort=order, title=None, axis=None)
    chart = alt.Chart(pd.DataFrame(rows)).encode(y=y)
    bars = chart.mark_bar(size=28, stroke="#FFFFFF", strokeWidth=2).encode(
        x=alt.X("start:Q", scale=scale, axis=None), x2="end:Q",
        color=alt.Color("result:N", scale=alt.Scale(domain=list(QA_COLORS),
                                                   range=list(QA_COLORS.values())), legend=None),
        tooltip=["version", "result", "count"])
    labels = chart.mark_text(fontSize=18, fontWeight="bold", baseline="middle").encode(
        x=alt.X("middle:Q", scale=scale, axis=None),
        text=alt.Text("count:Q", format="d"), color=alt.Color("ink:N", scale=None))
    names = alt.Chart(pd.DataFrame({"version": order})).mark_text(
        align="left", fontSize=19, color=INK).encode(y=y, x=alt.value(0), text="version:N")
    return (bars + labels + names).properties(height=len(order) * 38, padding=0).configure_view(stroke=None)


def _heldout_summary(held):
    grades, n = held["grades"], held["questions"]["answerable"]
    before, after = grades["before"], grades["after"]
    invented = "none invented" if before["invented"] == 0 else f"{before['invented']} invented"
    st.subheader(f"On ten unused tenders: {before['fully_correct']} of {n} fully correct, "
                 f"{before['wrong']} wrong, {invented}")
    st.write(f"The main weakness was refusing: {before['no_answer']} answerable questions got no answer. "
             f"After a fix, the same questions gave {after['fully_correct']} of {n}. "
             "That second number is not independent.")


def _heldout_details(held):
    """Call inside the Details expander."""
    grades, n = held["grades"], held["questions"]["answerable"]
    before, after = grades["before"], grades["after"]

    def share(value):
        return f"{round(100 * value / n)}%"

    st.markdown("**Ten unused tenders, 36 questions**")
    table(st, ("Outcome", "First run", "After the fix, same questions"), [
        (f"Fully correct (of {n} answerable)", f"{before['fully_correct']} ({share(before['fully_correct'])})",
         f"{after['fully_correct']} ({share(after['fully_correct'])})"),
        ("Partly correct", before["partly_correct"], after["partly_correct"]),
        ("Wrong", before["wrong"], after["wrong"]),
        ("No answer although the document has one", before["no_answer"], after["no_answer"]),
        (f"Invented answer (of {held['questions']['without_answer']} without an answer)",
         before["invented"], after["invented"]),
    ], widths=(46, 27, 27))
    _sources(HELDOUT, "results/heldout/README.md")


def _answer_quality_tab():
    data = _load("results/qa/summary.json", "Answer quality results")
    if not data:
        return
    progress = data["progression"]
    versions = progress["versions"]
    first, previous, final = versions[0], versions[-2], versions[-1]
    later = data["later_documents"]
    notices, long_docs = later["notice_set"], later["long_documents"]
    def full(block, i):
        return block["versions"][i]["F"]
    st.subheader("Evaluating the Complete System")
    _legend(QA_COLORS.items())
    st.altair_chart(_qa_chart(data), width="stretch")
    st.write(f"Fully correct answers rose from {first['F']} to {final['F']} out of {progress['n']} "
             f"development questions. Wrong answers fell from {first['W']} to {final['W']}. "
             f"The final version did better on later notices ({full(notices,-2)} to {full(notices,-1)} of "
             f"{notices['n']}), which is why we chose it over the version with {previous['F']} fully correct answers.")
    st.caption("The questions were used during development. An AI assistant proposed the grades and the team checked them.")
    heldout = _heldout()
    if heldout:
        _heldout_summary(heldout)
    cases = _load(CASES, "Test cases")
    if cases:
        level = Counter(case["difficulty"] for case in cases)
        combined = sum({"document", "database"} <= set(case["sources"]) for case in cases)
        st.write(f"We also prepared {len(cases)} checked test cases: {level['easy']} easy, {level['medium']} medium "
                 f"and {level['hard']} hard. {combined} of them combine a PDF requirement with company facts.")
    if show_details():
        with details(st, "Details"):
            if heldout:
                _heldout_details(heldout)
            finding(st, f"{len(versions)} versions on the same {progress['n']} questions.",
                    f"Fully correct answers rose from {first['F']} to {final['F']}. Wrong answers fell from {first['W']} to {final['W']}.",
                    f"We chose the final version. It scored lower here ({previous['F']} to {final['F']}) but improved on later notices "
                    f"({full(notices,-2)} to {full(notices,-1)} of {notices['n']}) and held steady on long documents "
                    f"({full(long_docs,-1)} of {long_docs['n']}).")
            st.markdown("**Later documents**")
            table(st, ("Set", "Previous version", "Final version"), [
                (f"{block['documents']} {name}", f"{full(block,-2)} / {block['n']}", f"{full(block,-1)} / {block['n']}")
                for block, name in ((notices, "notices"), (long_docs, "long tender documents"))
            ])
            st.caption(f"We had already examined the {notices['n']} questions on later notices when we scored the final version.")
            early = data["first_system"]
            st.write(f"On a different earlier set of {early['n']} questions, the first system scored "
                     f"{full(early,0)} fully correct answers and the document knowledge base scored {full(early,1)}.")
            st.markdown("**Read these numbers with care**")
            st.write(f"The system knew which document to search. It gave a wrong answer to {progress['wrong_absent']} "
                     f"of the {progress['absent']} questions with no answer in the document.")
            st.write("In the GPU demo, “Use the generative model directly” is on by default, so the language model answers "
                     "and skips the measured final version. With it off, or in CPU mode, the app tries the final verification path first.")
            table(st, ("Version", "Stage", "Source"), [(v["name"], v["stage"], v["source"]) for v in versions])
            st.caption("The first row comes from a local provisional score file. These live checks use current evidence and do not replay saved answers.")
            for block in (progress, notices, early):
                st.caption(block["source"])
            st.caption("app/flow_page.py · app/answer_panel.py · app/live_scoped_qa.py")


def _examples_tab():
    examples = _load("results/examples.json", "Examples")
    if not examples:
        return
    st.subheader("Understanding Successes and Failures")
    st.write("These examples show correctly retrieved financial requirements, improved structured extraction, "
             "and incomplete or unsupported model outputs.")
    by_id = {r["id"]: r for r in examples}
    table(st, ("Outcome", "Question or excerpt", "System output", "Correct answer"), [
        (r["outcome"], r["question"], r["output"], r["correct"])
        for r in (by_id[key] for key in EXAMPLE_IDS)
    ], widths=(14, 26, 30, 30), highlight=GOOD_OUTCOMES, alert=FAILED_OUTCOMES)
    st.caption("These examples come from different runs. They illustrate individual cases and cannot estimate accuracy.")
    if show_details():
        with details(st, "Details"):
            finding(st, "Recorded answers and extracted conditions against their source pages.",
                    "The model found some thresholds but also missed an alternative and named a winner without evidence.",
                    "Show the source for review. Check whether search found the page that answers the question.")
            table(st, ("Outcome", "Question or excerpt", "System output", "Correct answer", "Why"), [
                (r["outcome"], r["question"], r["output"], r["correct"], r["why"]) for r in examples
            ], widths=(14, 21, 24, 21, 20), highlight=GOOD_OUTCOMES, alert=FAILED_OUTCOMES)
            st.write("Answers are excerpts. Structured model outputs are shown in plain English.")
            table(st, ("Example", "Source", "Record"), [(r["id"], r["source"], r["record"]) for r in examples],
                  widths=(15, 45, 40))


def render(st, page="Results"):
    pages = {"Problem & value": _problem_page, "Architecture": _architecture_page,
             "Limitations": _limitations_page}
    if page in pages:
        pages[page]()
        return
    page_header(st, "Results", "Each comparison uses saved results from the same questions or excerpts.")
    tabs = {"Chunking": _chunking_tab, "Reranking": _reranking_tab, "Advanced RAG": _retrieval_tab,
            "Prompts": _prompts_tab, "Fine-tuning": _fine_tuning_tab,
            "Answer quality": _answer_quality_tab, "Examples": _examples_tab}
    for tab, show in zip(st.tabs(list(tabs)), tabs.values()):
        with tab:
            show()

"""Presentation pages. The only inputs are saved records and public source files."""
from __future__ import annotations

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
CASES = "data/eval/eval_cases.jsonl"
REPORT = "docs/SUBMISSION_REPORT.md"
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
    page_header(st, "Which tender conditions does a small company miss?", "")
    left, right = st.columns([.92, 1.08], gap="large")
    with left:
        st.subheader("The problem")
        st.write("A small software company must check long tender PDFs and notices against its own records. "
                 "A condition can sit on one page and its exception on another.")
    with right:
        st.subheader("What TenderAI does")
        st.markdown("1. Find the tender notice.\n"
                    "2. Extract requirements with page numbers.\n"
                    "3. Compare them with company facts using fixed rules.\n"
                    "4. Show what changes if the company changes one fact.")
    st.write("**Limits** · TenderAI does not decide eligibility or predict who will win.")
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
        _sources("docs/PRD.md", REPORT, "results/run2/documents.json", "data/samples/ted_notices.json")


def _architecture_svg():
    """Dense and keyword search share a source and merge before reranking."""
    paths = (
        ("Answer a question", ("PDF pages\nand chunks", ("MiniLM vectors\n(Chroma)", "BM25"), "Rank fusion", "Optional\nreranker", "Qwen with\nfull pages", "Check\ncitations"), {1, 3, 4}),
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
    page_header(st, "Architecture", "Models find passages and draft answers. Fixed rules compare company facts.")
    _legend((("Model", BLUE), ("Rules, search and storage", GRAY)))
    st.markdown(_architecture_svg(), unsafe_allow_html=True)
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
                ("Reranker", f"{f['reranker']} (optional, off by default)", "Checks each passage against the question.",
                 "It slowed search and ranked answers lower overall."),
                ("Language model", f"{model} in {f['bits']}-bit", "Fits on a local GPU with limited memory.",
                 "It can miss details or invent them."),
                ("Fine-tuning", "LoRA adapter", "Teaches the model to extract structured requirements.",
                 "A valid format can still hide a missed condition."),
                ("Decision engine", "Fixed rules", "Applies the same checks to current and proposed facts.",
                 "It cannot verify that a source is true."),
            ], widths=(17, 24, 29, 30))
        _sources(REPORT, ARCH)


def _limitations_page():
    page_header(st, "Limitations", "")
    st.markdown(
        "- **Prototype** · An academic demo. It gives no legal advice or eligibility decision.\n"
        "- **Small tests** · The test sets were small and used during development.\n"
        "- **Provisional grades** · Answer grades still need human approval.\n"
        "- **Small models** · They can miss conditions or invent facts.\n"
        "- **Check the source** · A person must check the source page before acting on a result."
    )
    with details(st, "Details"):
        table(st, ("Limit", "What it means"), [
            ("Prototype", "This is an academic prototype. It gives no legal advice, eligibility decision or prediction of winning."),
            ("Small tests", "The test sets were small and used during development. They do not show how well the system works on new tenders."),
            ("Provisional grades", "Answer grades still need human approval. A correct citation can accompany a wrong answer."),
            ("Reranking and small models", "Reranking made search slower and lowered the average ranking score. Small models can miss alternatives or invent facts."),
            ("Privacy", "The demo runs locally with public documents and synthetic company data. It sends no company data to a cloud model."),
            ("Responsible use", "Missing facts stay Unknown. Fixed rules compare the facts. Check the source pages and review draft requirements before relying on them."),
        ], widths=(26, 74))
        _sources(REPORT, "docs/PRD.md", ARCH, RUN, "docs/validation/STAGE22-QA.md",
                 "docs/validation/FINE-TUNING-PAIRED-2026-12-19.md")


def _retrieval():
    return _load(RAG + "retrieval_summary.json", "Retrieval results")


def _sample(data):
    st.caption(f"{data['dense_fixed']['n']} questions with known correct pages. "
               "This small set cannot show how other tenders will rank.")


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
    st.subheader("Sections ranked the first match higher. Fixed chunks found more pages.")
    _, fixed, section = groups[1]
    _pairs([("First correct page ranks higher (MRR@5)", data[section]["mrr@5"], data[fixed]["mrr@5"]),
            ("More correct pages found (Recall@5)", data[section]["recall@5"], data[fixed]["recall@5"])],
           ("Sections", "Fixed chunks"), x_title="Higher is better")
    st.write("We kept fixed chunks because they find more correct pages.")
    _sample(data)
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


def _rerank_examples(f):
    records = _load(RAG + "retrieval_per_case.jsonl", "Page rankings")
    cases = _load(CASES, "Questions")
    docs = _load("docs/SOURCE_DOCUMENTS.json", "Document names")
    if not records or not cases or not docs:
        return
    names = _document_names(docs)
    questions = {case["id"]: case["question"] for case in cases}
    by_case = {(r["id"], r["config"]): r for r in records}
    st.subheader("Which pages moved without the filter?")
    for case in ("D09", "X01"):
        before, after = (by_case[case, cfg] for cfg in (PARENT, RERANK))
        st.write(f"**{case}** · {questions[case]}")
        def page_label(page):
            match = " · Correct" if page in before["gold"] else ""
            return f"{names[page[0]]} p. {page[1]}{match}"
        pairs = [[rank, page_label(a), page_label(b)]
                 for rank, (a, b) in enumerate(zip(before["pages"], after["pages"]), 1)]
        table(st, ("Rank", f"Before · score {before['mrr@5']:.2f}", f"After · score {after['mrr@5']:.2f}"),
              pairs, widths=(10, 45, 45), highlight=[page_label(page) for page in before["gold"]])
        if len(before["gold"]) > 1:
            missed = [page_label(p).split(" ·")[0] for p in before["gold"]
                      if p not in before["pages"] and p not in after["pages"]]
            if missed:
                st.caption(f"Both lists missed another required page, {', '.join(missed)}.")
    st.write(f"To see this comparison live, open Live demo step {f['question_step']} and turn on Reranking in Advanced search settings.")


def _reranking_tab():
    data, f = _retrieval(), _load(FACTS, "Reranker details")
    if not data or not f:
        return
    st.subheader("Reranking slowed search and lowered the average ranking score")
    groups = [("No filter", PARENT, RERANK), ("Procedure filter", SCOPE, RERANK + "_scoped")]
    _pairs([(label + " · MRR@5", data[before]["mrr@5"], data[after]["mrr@5"])
            for label, before, after in groups], ("Before · no reranking", "After · reranking"), chosen=0,
           x_title="MRR@5 (higher is better)")
    st.write("Reranking is optional and off by default.")
    _sample(data)
    with details(st, "Details"):
        finding(st, "A cross-encoder scored each passage against the question. We tried it with and without a procedure filter.",
                "The first correct page ranked lower on average. With the filter, reranking did find more correct pages in the top five.",
                "Reranking is optional and off by default. Both searches were faster and ranked the first match better without it.")
        _rank_table(data, [(f"{label} · {step}", key) for label, before, after in groups
                           for step, key in (("Before", before), ("After", after))])
        _rerank_examples(f)
        _sources(RAG + "retrieval_summary.json", RAG + "retrieval_per_case.jsonl", CASES,
                 "docs/SOURCE_DOCUMENTS.json", "app/flow_page.py")


def _retrieval_tab():
    data = _retrieval()
    if not data:
        return
    st.subheader("Hybrid search improved ranking. The procedure filter helped further.")
    configs = [("Dense search", "dense_fixed"), ("+ Hybrid search", "hybrid_fixed"),
               ("+ Parent page context", PARENT), ("+ Procedure filter", SCOPE)]
    st.altair_chart(_bar_chart([dict(label=name, value=data[key]["mrr@5"], chosen=key == SCOPE)
                                for name, key in configs], "MRR@5 (higher is better)"), width="stretch")
    st.write("We use hybrid search with full pages and a procedure filter.")
    _sample(data)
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
        _sources(RAG + "retrieval_summary.json", RAG + "generation_predictions.jsonl", RUN, REPORT)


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
    st.subheader("The advanced prompt cited more correct pages but covered fewer answer points")
    _pairs([(name, scoped["baseline"][key], scoped["advanced"][key])
            for name, key in (("Correct page cited · higher is better", "cites"),
                              ("Unsupported citation · lower is better", "unsupported"))],
           ("Baseline", "Advanced"), percent=True)
    st.write("The advanced prompt cites better, but its answers cover fewer expected points.")
    n = scoped["baseline"]
    st.caption(f"{n['unsupported_n']} questions per setup, {n['cites_n']} with a known page. "
               "Word overlap estimates coverage and cannot establish correctness.")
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
    st.subheader(f"Fine-tuning raised Core F1 from {paired['base']['core_f1']:.0f}% to "
                 f"{paired['fine_tuned']['core_f1']:.0f}%; two-step extraction reached {method['core_f1']:.0f}%")
    st.altair_chart(_bar_chart([dict(label=name, value=model["core_f1"] / 100, chosen=model is method)
                                for name, model in models], percent=True), width="stretch")
    st.write("Core F1 balances correct extracted conditions against the required ones found. Higher is better.")
    history = _load("results/v5/training_history.json", "Training history")
    if history:
        st.markdown("**Training and validation loss** (lower is better)")
        _legend((("Training", GRAY), ("Validation", BLUE)))
        st.altair_chart(_loss_chart(history), width="stretch")
    st.write(f"Setup: {t['base_model']} with {t['quantization']}, trained on {t['training_examples']:,} "
             f"synthetic examples in {round(t['seconds'] / 60)} minutes on an {t['gpu']} {t['gpu_gb']} GB GPU.")
    st.caption(f"{paired['n']} real excerpts, inspected during development.")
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
                 paired["source"], method["source"], t["source"], data["retraining"]["source"], REPORT, RUN,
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
    st.subheader(f"Fully correct answers rose from {first['F']} to {final['F']} out of {progress['n']}")
    _legend(QA_COLORS.items())
    st.altair_chart(_qa_chart(data), width="stretch")
    st.write(f"Wrong answers fell from {first['W']} to {final['W']}. "
             f"The final version did better on later notices ({full(notices,-2)} to {full(notices,-1)} of "
             f"{notices['n']}), which is why we chose it over the version with {previous['F']} fully correct answers.")
    st.caption("The questions were used during development. The grades are provisional and lack human approval.")
    with details(st, "Details"):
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
    st.subheader("What works and what fails")
    by_id = {r["id"]: r for r in examples}
    table(st, ("Outcome", "Question or excerpt", "System output", "Correct answer"), [
        (r["outcome"], r["question"], r["output"], r["correct"])
        for r in (by_id[key] for key in EXAMPLE_IDS)
    ], widths=(14, 26, 30, 30), highlight=GOOD_OUTCOMES, alert=FAILED_OUTCOMES)
    st.caption("These examples come from different runs. They illustrate individual cases and cannot estimate accuracy.")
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

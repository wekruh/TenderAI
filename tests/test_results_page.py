"""Offline checks for the saved-results presenter page."""
import importlib.util
import json
import pathlib
import os
import re
import tempfile
import unittest
from unittest.mock import MagicMock, patch

try:
    from streamlit.testing.v1 import AppTest
    import altair  # noqa: F401
except ImportError:
    AppTest = None

ROOT = pathlib.Path(__file__).resolve().parents[1]


def visible_html(container, details):
    """HTML elements of a page or tab that sit outside its Details expander."""
    inside = {x.proto.body for x in details.get("html")}
    return [x.proto.body for x in container.get("html") if x.proto.body not in inside]


class ResultsDataTests(unittest.TestCase):
    def test_answer_quality_counts_sources_and_denominators(self):
        data = json.loads((ROOT / "results/qa/summary.json").read_text(encoding="utf-8"))
        named = []
        for block in (data["progression"], data["first_system"]):
            for row in block["versions"]:
                self.assertEqual(sum(row[key] for key in ("F", "P", "W", "N")), block["n"])
                source = row.get("source", block["source"])
                if source.startswith("docs/"):
                    named.append((row, source))
        for block in data["later_documents"].values():
            for row in block["versions"]:
                self.assertEqual(sum(row[key] for key in ("F", "P", "W", "N")), block["n"])
                named.append((row, row.get("source", block["source"])))
        for row, source in named:
            text = (ROOT / source).read_text(encoding="utf-8")
            counts = [row[key] for key in ("F", "P", "W", "N")]
            if source.endswith("STAGE13-QA.md"):
                expected = (("Fully correct", 34, 59), ("Partial", 3, 6),
                            ("Wrong", 14, 14), ("Abstained", 49, 21))
                for label, cplus, kb in expected:
                    self.assertIn(f"| {label} | {cplus} | {kb} |", text)
            else:
                self.assertTrue(any(re.search(r"\|[^\n|]*\|\s*" + r"\s*\|\s*".join(map(str, counts)) + r"\s*\|", line)
                                    for line in text.splitlines()), f"{row['name']} counts not found in {source}")

    @unittest.skipUnless(importlib.util.find_spec('altair'), 'altair is not installed')
    def test_answer_quality_tab_renders_without_exception(self):
        from app import results_page
        with patch.object(results_page, "st") as ui:
            results_page._answer_quality_tab()
        ui.altair_chart.assert_called_once()
        chart = ui.altair_chart.call_args.args[0]
        self.assertEqual(results_page.QA_COLORS["Wrong"], "#B3403A")
        wrong = chart.data[chart.data["result"] == "Wrong"]
        self.assertEqual(set(wrong["ink"]), {"#FFFFFF"})

    def test_heldout_summary_equals_counts_from_question_results(self):
        base = ROOT / "results/heldout"

        def rows_of(name):
            return [json.loads(line) for line in (base / name).read_text(encoding="utf-8").splitlines() if line.strip()]

        rows = rows_of("question_results.jsonl")
        questions = {q["id"]: q for q in rows_of("questions.jsonl")}
        summary = json.loads((base / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 36)
        self.assertEqual({r["id"] for r in rows}, set(questions))
        grades = ("fully_correct", "partly_correct", "wrong", "no_answer", "correct_refusal")
        for side in ("before", "after"):
            counted = {grade: sum(r[side]["grade"] == grade for r in rows) for grade in grades}
            counted["invented"] = sum(1 for r in rows if not r["answerable"] and r[side]["status"] == "answered")
            self.assertEqual({key: summary["grades"][side][key] for key in counted}, counted, side)
        answerable = [r for r in rows if r["answerable"]]
        self.assertEqual(summary["questions"]["answerable"], len(answerable))
        self.assertEqual(summary["questions"]["without_answer"], len(rows) - len(answerable))
        self.assertEqual(summary["answerable_fully_correct"]["before"],
                         sum(r["before"]["grade"] == "fully_correct" for r in answerable))
        for level, block in summary["questions"]["by_difficulty"].items():
            group = [r for r in rows if r["difficulty"] == level]
            self.assertEqual(block["questions"], len(group), level)
            self.assertEqual(block["before_fully_correct"], sum(r["before"]["grade"] == "fully_correct" for r in group), level)
            self.assertEqual(block["after_fully_correct"], sum(r["after"]["grade"] == "fully_correct" for r in group), level)
        evidence = {qid: {e["page"] for e in q["evidence"]} for qid, q in questions.items()}
        self.assertEqual(summary["page_hits"]["evidence_page_in_top5"],
                         sum(bool(set(r["retrieved_pages"][:5]) & evidence[r["id"]]) for r in answerable))
        self.assertEqual(summary["page_hits"]["evidence_page_in_top1"],
                         sum(bool(set(r["retrieved_pages"][:1]) & evidence[r["id"]]) for r in answerable))
        for side in ("before", "after"):
            answered = [r for r in rows if r[side]["status"] == "answered"]
            cited = sum(bool(set(r[side]["cited_pages"]) & evidence[r["id"]]) for r in answered)
            self.assertEqual(summary["cited_pages"][side], {"answered": len(answered), "cites_evidence_page": cited}, side)
        self.assertEqual(summary["fallback"]["question_ids"], [r["id"] for r in rows if r["after"]["fallback"]])
        probes = rows_of("probes.jsonl")
        self.assertEqual(summary["probes"]["n"], len(probes))
        self.assertEqual(summary["probes"]["fallback"], sum(p["fallback"] for p in probes))
        self.assertLess(summary["probes"]["highest_margin"], 0.0)

    def test_heldout_files_hold_no_local_paths_or_user_names(self):
        for path in (ROOT / "results/heldout").iterdir():
            if path.suffix not in (".json", ".jsonl", ".md"):
                continue
            text = path.read_text(encoding="utf-8")
            for marker in ("emmim", "C:\\", "Users", "TenderAI-heldout"):
                self.assertNotIn(marker, text, path.name)

    @unittest.skipUnless(importlib.util.find_spec('altair'), 'altair is not installed')
    def test_heldout_loader_returns_none_when_summary_is_missing(self):
        from app import results_page
        original_root = results_page.ROOT
        with tempfile.TemporaryDirectory() as temporary:
            results_page.ROOT = pathlib.Path(temporary)
            try:
                self.assertIsNone(results_page._heldout())
            finally:
                results_page.ROOT = original_root

    @unittest.skipUnless(importlib.util.find_spec('altair'), 'altair is not installed')
    @patch.dict(os.environ, {'TENDERAI_ADDITIONAL_TOOLS': '1'})
    def test_examples_show_four_outcomes_and_keep_all_eight_in_details(self):
        # Layout change: four chosen rows are visible; the full table with "Why" and the sources are in Details.
        import html as html_lib
        from app import results_page as results
        with patch.object(results, "st") as ui:
            results._examples_tab()
        ui.altair_chart.assert_not_called()
        visible, full, sources = (c.args[0] for c in ui.html.call_args_list)
        self.assertIn("<tr><th>Outcome</th>", visible)
        self.assertEqual(visible.count("<tr>"), 5)
        self.assertIn("tenderai-alert", visible)
        self.assertIn("tenderai-accent", visible)
        self.assertIn("#B3403A", (ROOT / "app/theme.py").read_text(encoding="utf-8"))
        chosen = {"demo-02", "ec_f1", "euspa_t5", "T20-024"}
        for row in json.loads((ROOT / "results/examples.json").read_text(encoding="utf-8")):
            self.assertIn(row["id"], sources)
            self.assertIn(html_lib.escape(row["why"]), full)
            if row["id"] in chosen:
                self.assertIn(html_lib.escape(row["correct"]), visible)
            else:
                self.assertNotIn(html_lib.escape(row["correct"]), visible)
                self.assertNotIn(row["id"], visible)

    def test_saved_values_and_sources_match_repository_files(self):
        summary = json.loads((ROOT / "results/v5/summary.json").read_text(encoding="utf-8"))
        for block in summary.values():
            source = pathlib.Path(block["source"])
            self.assertFalse(source.is_absolute())
            self.assertNotIn("..", source.parts)
            self.assertTrue((ROOT / source).is_file())

        paired = summary["paired_real_development"]
        source_text = (ROOT / paired["source"]).read_text(encoding="utf-8")
        for value in paired["base"].values():
            self.assertIn(f"{value:g}%", source_text)
        self.assertIn(f"{paired['fine_tuned']['core_f1']:.2f}%", source_text)
        training = summary["training"]
        training_text = (ROOT / training["source"]).read_text(encoding="utf-8")
        self.assertIn(str(training["training_examples"]), training_text)
        self.assertIn(str(training["seconds"]), training_text)

        records = json.loads((ROOT / "results/run2/rag/generation_rescored.json").read_text(encoding="utf-8"))
        for prompt, citation_rate, unsupported_rate in (
            ("baseline", .053, .200), ("advanced", .474, 0.0),
        ):
            selected = [
                row["scores"] for row in records
                if row.get("config") == "hybrid_parent_fixed_scoped"
                and row.get("prompt") == prompt
            ]
            self.assertEqual(len(selected), 20)
            citations = [row["cites_gold_page"] for row in selected if row.get("cites_gold_page") is not None]
            self.assertAlmostEqual(sum(bool(value) for value in citations) / len(citations), citation_rate, places=3)
            self.assertAlmostEqual(
                sum(bool(row.get("has_unsupported_citation")) for row in selected) / len(selected),
                unsupported_rate,
                places=3,
            )

    def test_presentation_facts_are_from_run_and_code(self):
        from core.ingestion import pipeline

        facts = json.loads((ROOT / "results/presentation.json").read_text(encoding="utf-8"))
        self.assertEqual((facts["fixed"], facts["overlap"]), pipeline.fixed.__defaults__)
        self.assertEqual((facts["section"],), pipeline.sections.__defaults__)
        run = (ROOT / "results/run2/README.md").read_text(encoding="utf-8")
        for key, count in facts["chunks"].items():
            self.assertIn(f"{count:,} {key}".replace(",", " "), run)
        for config, prompts in facts["coverage"].items():
            for prompt, value in prompts.items():
                self.assertIn(f"| {config} · {prompt} | {value:.3f} |", run)
        self.assertIn("| Core condition F1 | " + " | ".join(
            f"{v:.3f}" for v in facts["earlier"]) + " |", run.replace("**", ""))
        report_path = ROOT / "outputs/report/SUBMISSION_REPORT.md"
        if report_path.is_file():
            report = report_path.read_text(encoding="utf-8")
            for field in ("embedding", "reranker", "small_model"):
                self.assertIn(facts[field], report)
            self.assertIn(f"{facts['bits']}-bit loading", report)
        self.assertIn(f"{facts['few_shot']}-shot", run)
        self.assertIn(f"{facts['question_step']}. Question",
                      (ROOT / "app/flow_page.py").read_text(encoding="utf-8"))

    def test_all_extraction_metrics_against_report_tables(self):
        data = json.loads((ROOT / "results/v5/summary.json").read_text(encoding="utf-8"))

        def metrics(source, label):
            text = (ROOT / source).read_text(encoding="utf-8")
            row = next(line for line in text.splitlines() if line.startswith(f"| {label} |"))
            return [float(cell.strip(" %")) for cell in row.split("|")[2:-1]]

        paired, method = data["paired_real_development"], data["method_f"]
        for label, key in (("Core F1", "core_f1"), ("Precision", "precision"), ("Recall", "recall"),
                           ("Schema validity", "schema_validity"), ("Exact match", "exact_match"),
                           ("Field F1", "field_f1")):
            self.assertEqual([paired["base"][key], paired["fine_tuned"][key]], metrics(paired["source"], label))
            name = "Core " + label.lower() if key in ("precision", "recall") else label
            self.assertEqual(method[key], metrics(method["source"], name)[2])
        self.assertEqual([data["other_methods"][k] for k in "AEFGH"], metrics(method["source"], "Core F1"))
        retrain = data["retraining"]
        for label, key in (("Core F1", "core_f1"), ("Recall", "recall")):
            self.assertEqual(retrain[key], metrics(retrain["source"], label)[1:])
        self.assertEqual(retrain["synthetic"], metrics(retrain["source"], "Core F1, 46 cases"))

    def test_training_history_and_setup_against_recorded_run(self):
        def read(path):
            return json.loads(path.read_text(encoding="utf-8"))
        v5 = ROOT / "results/v5"
        training = read(v5 / "summary.json")["training"]
        history = read(v5 / "training_history.json")
        self.assertTrue(all(set(r) in ({"step", "loss"}, {"step", "eval_loss"}) and
                            all(type(x) in (int, float) and x > 0 for x in r.values()) for r in history))
        best = min((r for r in history if "eval_loss" in r), key=lambda r: r["eval_loss"])
        self.assertEqual(best["step"], training["best_step"])
        self.assertAlmostEqual(best["eval_loss"], training["best_validation_loss"], places=8)
        self.assertNotIn(502, [r["step"] for r in history])
        folder = pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "TenderAI-v5/full-retry"
        if (folder / "training_log.json").exists():
            log = read(folder / "training_log.json")
            self.assertEqual(log[-1]["eval_loss"], best["eval_loss"])
            self.assertEqual(log[-1]["step"], 502)
            self.assertEqual(history, [{k: row[k] for k in ("step", "loss", "eval_loss") if k in row}
                                       for row in log[:-1] if "loss" in row or "eval_loss" in row])
            spec, run = read(folder / "training_spec.json"), read(folder / "run_info.json")
            self.assertEqual(spec, run["spec"])
            for key, src in (("batch", "batch"), ("accumulation", "grad_accum"), ("rank", "lora_r"),
                             ("alpha", "lora_alpha"), ("dropout", "lora_dropout"), ("learning_rate", "lr"),
                             ("scheduler", "scheduler"), ("epochs", "epochs")):
                self.assertEqual(training[key], spec[src])
            self.assertEqual(training["base_model"], spec["model"].split("/")[-1])
            self.assertEqual(training["training_examples"], run["examples"]["train"])
            self.assertEqual(training["validation_examples"], run["examples"]["valid"])
            self.assertEqual(training["seconds"], run["runtime_seconds"])
            self.assertIn(training["gpu"], run["gpu"])

    def test_examples_public_short_and_source_backed(self):
        def read(path):
            return json.loads(path.read_text(encoding="utf-8-sig"))

        def index(records):
            return {r["id"]: r for r in records}

        for path in (ROOT / "results").rglob("*.json"):
            self.assertNotRegex(path.read_text(encoding="utf-8"),
                                r"(?i)\b[a-z]:(?:\\\\|/)|/Users/|/home/|%LOCALAPPDATA%")
        examples = index(read(ROOT / "results/examples.json"))
        self.assertEqual(set(examples), {"demo-02", "demo-15", "demo-08", "demo-13", "D02",
                                         "ec_f1", "euspa_t5", "T20-024"})
        for key, r in examples.items():
            self.assertTrue((ROOT / r["source"]).is_file())
            for field in ("question", "output", "correct", "outcome", "why"):
                self.assertTrue(0 < len(r[field].split()) <= 40)
            if key.startswith("demo-"):
                self.assertIn(key, (ROOT / r["source"]).read_text(encoding="utf-8"))
        early = examples["euspa_t5"]
        first = json.loads((ROOT / early["source"]).read_text(encoding="utf-8").splitlines()[0])
        self.assertIn(early["question"], first["input"])
        self.assertTrue(first["parsed"]["expression"]["equivalent_accepted"])
        self.assertNotIn("compliant", first["raw_output"])
        self.assertIn("compliant", early["correct"])
        local = pathlib.Path(os.environ.get("LOCALAPPDATA", ""))
        demo = local / "TenderAI-final-rehearsal/qa-results.json"
        if demo.exists():
            answers = index(read(demo))
            refs = index(read(local / "TenderAI-demo-qa/references.json"))
            questions = index(read(local / "TenderAI-demo-qa/questions.json"))
            for key in ("demo-02", "demo-15", "demo-08", "demo-13"):
                self.assertIn(examples[key]["output"], answers[key]["answer"])
                self.assertEqual(examples[key]["question"], questions[key]["question"])
                self.assertEqual(examples[key]["correct"], refs[key]["reference"] + f" (p. {refs[key]['page']})")
        paired = local / "TenderAI-v5/real-eval/predictions.jsonl"
        if paired.exists():
            a, b = [r for r in map(json.loads, paired.read_text(encoding="utf-8").splitlines()) if r["id"] == "ec_f1"]
            self.assertEqual(json.loads(a["raw_output"])["expression"]["field"], "turnover_latest_year")
            self.assertEqual(json.loads(b["raw_output"]), b["reference"])
            self.assertIn(f"{b['reference']['expression']['value']:,}", examples["ec_f1"]["output"])
        refusal = local / "TenderAI-v5/pdf-qa.json"
        if refusal.exists():
            row = index(read(refusal)["rows"])["D02"]
            self.assertFalse(set(row["gold_pages"]) & set(row["retrieved_pages"]))
            self.assertEqual(examples["D02"]["output"], row["answer"]["answer"])
        replay = local / "TenderAI-stage22-release/primary.jsonl"
        if replay.exists():
            row = index(map(json.loads, replay.read_text(encoding="utf-8").splitlines()))["T20-024"]
            self.assertEqual(examples[row["id"]]["output"], row["targeted"]["answer"])
            self.assertEqual(examples[row["id"]]["question"], row["question"])
            self.assertFalse(read(local / "TenderAI-stage20/references-private.json")[row["id"]]["answerable"])

    @unittest.skipUnless(importlib.util.find_spec('altair'), 'altair is not installed')
    def test_prompt_pair_and_ranked_pages_match_the_evaluation(self):
        from app.results_page import _document_names
        def read_lines(path):
            return list(map(json.loads, (ROOT / path).read_text(encoding="utf-8").splitlines()))
        cases = {r["id"]: r for r in read_lines("data/eval/eval_cases.jsonl")}
        names = _document_names(json.loads((ROOT / "docs/SOURCE_DOCUMENTS.json").read_text(encoding="utf-8")))
        ranked = read_lines("results/run2/rag/retrieval_per_case.jsonl")
        for key, scores in (("D09", (1, .25)), ("X01", (1/3, 1))):
            for cfg, score in zip(("hybrid_parent_fixed", "hybrid_parent_rerank_fixed"), scores):
                r = next(r for r in ranked if r["id"] == key and r["config"] == cfg)
                self.assertEqual(len(r["pages"]), 5)
                self.assertEqual(r["mrr@5"], score)
                self.assertEqual(1 / next(i for i, p in enumerate(r["pages"], 1) if p in r["gold"]), score)
                self.assertTrue(all(names[d] for d, _ in r["pages"]))
                self.assertEqual({p for d, p in r["gold"]}, {e["page"] for e in cases[key]["evidence"]})
        pair = {r["prompt"]: r for r in read_lines("results/run2/rag/generation_predictions.jsonl")
                if r["config"] == "hybrid_parent_fixed_scoped" and r["id"] == "D05"}
        ref = cases["D05"]["evidence"][0]
        for row in pair.values():
            self.assertEqual(cases["D05"]["question"], row["question"])
        self.assertIn([ref["document"], ref["page"]], pair["advanced"]["citations"])
        self.assertFalse(pair["baseline"]["citations"])

    @unittest.skipUnless(importlib.util.find_spec('altair'), 'altair is not installed')
    def test_architecture_geometry_and_color_groups(self):
        from app.results_page import _architecture_svg

        svg = _architecture_svg()
        self.assertIn('viewBox="0 0 1004 390"', svg)
        self.assertIn('font-size="18"', svg)
        self.assertIn('width="100%"', svg)
        self.assertIn('stroke="#005A70"', svg)
        self.assertIn('fill="#ffffff"', svg)
        self.assertIn("MiniLM", svg)
        self.assertIn("vectors", svg)
        self.assertIn("(Chroma)", svg)
        self.assertIn("BM25", svg)
        self.assertIn("Rank fusion", svg)
        self.assertIn("SQLite records +", svg)
        self.assertIn("TED notices", svg)
        self.assertIn("Draft for review", svg)
        self.assertIn("Check facts", svg)
        arrows = re.findall(r'<path d="([^"]+)"[^>]+marker-end="url\(#arrow\)"', svg)
        self.assertEqual(len(arrows), 13)
        # Both searches start at the chunks and return to fusion within the first lane.
        for path, (start, end) in zip(arrows[:4], [(80, 65), (65, 80), (104, 128), (128, 104)]):
            self.assertRegex(path, rf"^M[\d.]+ {start} H[\d.]+ V{end} H[\d.]+$")
        # The remaining arrows stay horizontal. No draft feeds directly into a decision.
        self.assertEqual([path.split()[1] for path in arrows[4:]], ["92"] * 3 + ["235"] * 3 + ["351"] * 3)
        for path in arrows[4:]:
            self.assertRegex(path, r"^M[\d.]+ \d+ H[\d.]+$")
        self.assertNotIn("rule-based", svg)

    @unittest.skipUnless(importlib.util.find_spec('altair'), 'altair is not installed')
    def test_prompt_values_are_derived_from_saved_records(self):
        from app.results_page import _prompt_values

        rows = json.loads((ROOT / "results/run2/rag/generation_rescored.json").read_text(encoding="utf-8"))
        values = _prompt_values(rows)
        self.assertAlmostEqual(values["baseline"]["cites"], .053, places=3)
        self.assertAlmostEqual(values["advanced"]["cites"], .474, places=3)
        self.assertEqual(values["advanced"]["unsupported"], 0)

        reranked = _prompt_values(rows, "hybrid_parent_rerank_fixed")
        self.assertEqual(
            (reranked["baseline"]["cites_count"], reranked["baseline"]["cites_n"]),
            (2, 19),
        )
        self.assertEqual(
            (reranked["advanced"]["cites_count"], reranked["advanced"]["cites_n"]),
            (7, 19),
        )
        self.assertEqual(
            (reranked["baseline"]["unsupported_count"], reranked["baseline"]["unsupported_n"]),
            (4, 20),
        )
        self.assertEqual(
            (reranked["advanced"]["unsupported_count"], reranked["advanced"]["unsupported_n"]),
            (1, 20),
        )
        self.assertEqual(reranked["baseline"]["cites"], 2 / 19)
        self.assertEqual(reranked["advanced"]["cites"], 7 / 19)
        self.assertEqual(reranked["baseline"]["unsupported"], 4 / 20)
        self.assertEqual(reranked["advanced"]["unsupported"], 1 / 20)


@unittest.skipIf(AppTest is None, "Streamlit or Altair is not installed")
class ResultsPageTests(unittest.TestCase):
    def setUp(self):
        mode = patch.dict(os.environ, {'TENDERAI_ADDITIONAL_TOOLS': '1'})
        mode.start()
        self.addCleanup(mode.stop)

    def test_comparison_charts_share_scales_and_label_positions(self):
        from app import results_page as results

        with patch.object(results, "st") as ui:
            ui.columns.side_effect = lambda count, **_: [MagicMock() for _ in range(count)]
            results._chunking_tab()
            results._reranking_tab()
            results._retrieval_tab()
            results._prompts_tab()
            results._fine_tuning_tab()
        render = ui.altair_chart
        self.assertEqual(render.call_count, 6)
        for index, call in enumerate(render.call_args_list):
            self.assertEqual(call.kwargs["width"], "stretch")
            spec = call.args[0].to_dict()
            if index == 5:
                lines, best, label = spec["layer"]
                self.assertEqual(lines["encoding"]["y"]["scale"]["type"], "log")
                self.assertEqual(best["mark"]["type"], "point")
                self.assertEqual(label["mark"]["text"], "Best at step 400")
                self.assertEqual(spec["height"], 170)
                continue
            bars, labels = spec["layer"]
            enc = bars["encoding"]
            self.assertEqual(enc["x"]["scale"]["domain"], [0, 1])
            self.assertEqual(enc["x"]["axis"]["values"], [0, .25, .5, .75, 1])
            self.assertEqual(enc["x"]["axis"]["format"], ".0%" if index >= 3 else ".2~f")
            self.assertEqual(enc["y"]["axis"]["labelColor"], "#1B2B36")
            self.assertEqual(enc["y"]["axis"]["labelFontSize"], 19)
            self.assertEqual(enc["y"], labels["encoding"]["y"])
            self.assertEqual(labels["encoding"]["text"]["format"], {3: ".1%", 4: ".2%"}.get(index, ".3f"))
            # Layout change: the axis titles say "higher is better" where the reader needs it.
            expected_title = {0: "Higher is better", 1: "MRR@5 (higher is better)",
                              2: "MRR@5 (higher is better)"}.get(index)
            self.assertEqual(enc["x"]["title"], expected_title)
            self.assertEqual(enc["color"]["scale"]["range"], [results.GRAY, results.BLUE])
            self.assertIsNone(enc["color"]["legend"])
            if index in (0, 3):
                series = {0: ["Sections", "Fixed chunks"], 3: ["Baseline", "Advanced"]}[index]
                self.assertEqual(enc["yOffset"]["sort"], series)
                self.assertEqual(enc["yOffset"], labels["encoding"]["yOffset"])
                self.assertEqual(spec["height"]["for"], "offset")
                self.assertNotIn("size", bars["mark"])
            if index in (1, 2, 4):
                self.assertEqual(bars["mark"]["size"], 30)
            if index == 4:
                self.assertEqual(enc["y"]["sort"], ["Base model", "Fine-tuned", "Fine-tuned + two-step extraction"])
        legends = [c.args[0] for c in ui.html.call_args_list if "inline-flex" in c.args[0]]
        self.assertEqual(len(legends), 3)  # the reranking chart has one series, so no legend
        self.assertTrue(all("width:15px;height:15px" in legend for legend in legends))

    def test_navigation_pages_open_without_exception(self):
        import database.store as store

        with patch.object(store, "seed", lambda connection: None), patch.dict(os.environ, {'TENDERAI_ADDITIONAL_TOOLS': '0', 'TENDERAI_DEMO_STATE': 'test-demo'}):
            app = AppTest.from_file(str(ROOT / "app/main.py"), default_timeout=30).run()
        self.assertFalse(app.exception, [error.message for error in app.exception])
        self.assertTrue(any("TenderAI – AI-Powered Tender Intelligence" == item.value for item in app.title))
        self.assertFalse(any(item.proto.label == 'Additional tools' for item in app.expander))
        self.assertEqual(
            [item.proto.page for item in app.get('page_link')],
            ['', 'architecture', 'live-demo', 'results', 'limitations', 'notices',
             'requirement-extraction'],
        )
        source = (ROOT / "app/main.py").read_text(encoding="utf-8")
        for route in ("problem-value", "architecture", "live-demo", "results", "limitations", "review", "notices", "company-scenario",
                      "requirement-extraction", "source-search", "upload-document"):
            self.assertIn(f"url_path='{route}'", source)
        self.assertIn("'Presentation': [_pages[name] for name in ('Problem & value', 'Architecture', 'Live demo', 'Results', 'Limitations')]", source)
        self.assertIn("'Tools': [_pages[name] for name in ('Source search', 'Notices', 'Requirement extraction')]", source)
        self.assertIn("'Additional tools': [_pages[name] for name in ('Review', 'Company and scenario', 'Upload document')]", source)

    def test_tools_launcher_shows_additional_navigation(self):
        import database.store as store

        with patch.object(store, 'seed', lambda connection: None), patch.dict(os.environ, {'TENDERAI_ADDITIONAL_TOOLS': '1', 'TENDERAI_DEMO_STATE': 'test-demo'}):
            app = AppTest.from_file(str(ROOT / 'app/main.py'), default_timeout=30).run()
        self.assertFalse(app.exception, [error.message for error in app.exception])
        self.assertEqual(
            [item.proto.page for item in app.get('page_link')],
            ['', 'architecture', 'live-demo', 'results', 'limitations', 'source-search', 'notices',
             'requirement-extraction', 'review', 'company-scenario', 'upload-document'],
        )
        self.assertTrue(any(item.value == '**Additional tools**' for item in app.markdown))

    def test_every_navigation_page_body_renders_without_exception(self):
        import database.store as store

        routes = ("problem-value", "architecture", "live-demo", "results", "limitations", "review", "notices", "company-scenario",
                  "requirement-extraction", "source-search", "upload-document")
        source = (ROOT / "app/main.py").read_text(encoding="utf-8")
        with patch.object(store, "seed", lambda connection: None):
            for route in routes:
                with self.subTest(route=route):
                    patched = source.replace(", default=True", "")
                    marker = f"url_path='{route}')"
                    self.assertIn(marker, patched)
                    patched = patched.replace(marker, f"url_path='{route}', default=True)")
                    path = ROOT / "app" / f".apptest-{route}.py"
                    try:
                        path.write_text(patched, encoding="utf-8")
                        app = AppTest.from_file(str(path), default_timeout=30).run()
                        self.assertFalse(app.exception, [error.message for error in app.exception])
                    finally:
                        path.unlink(missing_ok=True)

    def test_architecture_results_content_is_preserved(self):
        app = AppTest.from_string(
            "import streamlit as st\nfrom app.results_page import render\nrender(st)"
        ).run()
        self.assertFalse(app.exception, [error.message for error in app.exception])
        self.assertEqual([t.value for t in app.title], ["Results"])
        self.assertEqual([t.label for t in app.tabs],
                         ["Chunking", "Reranking", "Advanced RAG", "Prompts", "Fine-tuning",
                          "Answer quality", "Examples"])
        self.assertEqual(len(app.metric), 0)
        for tab in app.tabs:
            self.assertTrue(tab.subheader, tab.label)
            self.assertTrue(tab.caption, tab.label)
            self.assertTrue(any(x.label == "Details" for x in tab.expander), tab.label)
            self.assertTrue(any("<table" in x.proto.body for x in tab.get("html")), tab.label)
        setup = " ".join(x.proto.body for x in app.tabs[4].get("html"))
        earlier = json.loads((ROOT / "results/presentation.json").read_text(encoding="utf-8"))["earlier"]
        for score in earlier:
            self.assertIn(f"<td>{score:.1%}</td>", setup)
        for expected in ("Qwen2.5-3B-Instruct", "2,010 for training", "46 for validation",
                         "76 min", "RTX 4060 8 GB", "Synthetic examples", "2 epochs",
                         "Exact match", "Valid format", "Core F1", "Field F1", "71.11%"):
            self.assertIn(expected, setup)

    def test_each_results_tab_has_one_closed_details_and_one_visible_caption(self):
        app = AppTest.from_string(
            "import streamlit as st\nfrom app.results_page import render\nrender(st)"
        ).run()
        self.assertFalse(app.exception, [error.message for error in app.exception])
        for tab in app.tabs:
            self.assertEqual([e.label for e in tab.expander], ["Details"], tab.label)
            details = tab.expander[0]
            self.assertFalse(details.proto.expanded, tab.label)
            self.assertEqual(len(details.expander), 0, tab.label)
            self.assertEqual(len(tab.caption) - len(details.caption), 1, tab.label)
            visible = visible_html(tab, details)
            if tab.label == "Examples":
                self.assertEqual(len(visible), 1, tab.label)
                self.assertEqual(visible[0].count("<tr>"), 5)
            else:
                self.assertEqual([h for h in visible if "<table" in h], [], tab.label)
            self.assertTrue(any("<table" in h for h in (x.proto.body for x in details.get("html"))), tab.label)

    @patch.dict(os.environ, {'TENDERAI_ADDITIONAL_TOOLS': '0'})
    def test_presentation_mode_hides_details_and_keeps_results(self):
        for page in ('Problem & value', 'Architecture', 'Results', 'Limitations'):
            with self.subTest(page=page):
                app = AppTest.from_string(
                    'import streamlit as st\nfrom app.results_page import render\n'
                    f'render(st, {page!r})'
                ).run()
                self.assertFalse(app.exception, [error.message for error in app.exception])
                self.assertFalse(any(item.label.lower().startswith('details') for item in app.expander))
                self.assertTrue(app.title)
                if page == 'Results':
                    self.assertTrue(app.tabs)

    def test_chunking_chart_shows_only_the_hybrid_pair(self):
        from app import results_page as results
        with patch.object(results, "st") as ui:
            results._chunking_tab()
        ui.altair_chart.assert_called_once()
        spec = ui.altair_chart.call_args.args[0].to_dict()
        rows = next(iter(spec["datasets"].values()))
        labels = ["First correct page ranks higher (MRR@5)", "More correct pages found (Recall@5)"]
        self.assertEqual(sorted({r["label"] for r in rows}), sorted(labels))
        summary = json.loads((ROOT / "results/run2/rag/retrieval_summary.json").read_text(encoding="utf-8"))
        fixed = {r["label"]: r["value"] for r in rows if r["series"] == "Fixed chunks"}
        self.assertEqual(fixed[labels[0]], summary[results.RERANK]["mrr@5"])
        self.assertEqual(fixed[labels[1]], summary[results.RERANK]["recall@5"])
        self.assertIn("We selected fixed-size chunking because it retrieved more relevant evidence pages "
                      "in the earlier full-pipeline experiment.",
                      [c.args[0] for c in ui.write.call_args_list])

    def test_presentation_explains_model_chunking_and_training_choices(self):
        expected = {
            "Problem & value": (
                "A search engine only finds pages. Our language models also answer questions with sources "
                "and turn tender clauses into structured requirements.",),
            "Limitations": (
                "The models run locally. The demo uses public documents and synthetic company data.",),
            "Architecture": (
                "We chose MiniLM because it is small, runs quickly on a CPU and suits our English documents.",
                "We chose Qwen2.5-3B because it fits on our 8 GB GPU in 4-bit and can be fine-tuned locally."),
            "Results": (
                "Tender clauses contain exact codes, amounts and certificate names, so keyword matching matters. "
                "A condition and its exceptions can also be on different parts of the same page.",
                "The advanced prompt treats documents only as evidence, says “Insufficient evidence” when needed "
                "and returns the answer with citations in JSON.",
                "Settings: LoRA rank 16, learning rate 0.0001, and batch size 1 with 8 gradient accumulation steps.",
                "We also prepared 30 checked test cases: 10 easy, 13 medium and 7 hard. "
                "4 of them combine a PDF requirement with company facts.",
                "Section-based chunks group paragraphs within a page, up to 900 characters, without overlap.",
                "Section-based chunks ranked the first correct page higher, but fixed-size chunks found more correct pages.",
                "The training examples were generated from templates. The real excerpts were not used for training.",
                "Fine-tuning helps the model return structured requirements with the correct field, value, currency and period."),
        }
        with patch.dict("os.environ", {"TENDERAI_ADDITIONAL_TOOLS": "0"}):
            for page, sentences in expected.items():
                app = AppTest.from_string(
                    "import streamlit as st\nfrom app.results_page import render\n"
                    f"render(st, {page!r})"
                ).run()
                self.assertFalse(app.exception, [error.message for error in app.exception])
                text = " ".join(item.value for item in app.markdown)
                for sentence in sentences:
                    self.assertIn(sentence, text)

    def test_problem_architecture_and_limitations_keep_tables_in_details(self):
        for page in ("Problem & value", "Architecture", "Limitations"):
            with self.subTest(page=page):
                app = AppTest.from_string(
                    "import streamlit as st\nfrom app.results_page import render\n"
                    f"render(st, {page!r})"
                ).run()
                self.assertFalse(app.exception, [error.message for error in app.exception])
                self.assertEqual([e.label for e in app.expander], ["Details"])
                details = app.expander[0]
                self.assertTrue(any("<table" in x.proto.body for x in details.get("html")))
                self.assertFalse([h for h in visible_html(app, details) if "<table" in h])
                if page == "Limitations":
                    bullets = [m.value for m in app.markdown if m.value.startswith("- **")]
                    self.assertEqual(len(bullets[0].splitlines()), 6)
                    self.assertIn("one small set used unused tenders.", bullets[0])
                    limits = " ".join(x.proto.body for x in details.get("html"))
                    self.assertIn("One test used ten unused EU tenders", limits)

    def test_heldout_numbers_on_results_page_equal_summary(self):
        summary = json.loads((ROOT / "results/heldout/summary.json").read_text(encoding="utf-8"))
        before, after = summary["grades"]["before"], summary["grades"]["after"]
        n = summary["questions"]["answerable"]
        app = AppTest.from_string(
            "import streamlit as st\nfrom app.results_page import render\nrender(st)"
        ).run()
        self.assertFalse(app.exception, [error.message for error in app.exception])
        tab = next(t for t in app.tabs if t.label == "Answer quality")
        self.assertIn(f"On ten unused tenders: {before['fully_correct']} of {n} fully correct, "
                      f"{before['wrong']} wrong, none invented", [s.value for s in tab.subheader])
        text = " ".join(m.value for m in tab.markdown)
        self.assertIn(f"{before['no_answer']} answerable questions got no answer", text)
        self.assertIn(f"the same questions gave {after['fully_correct']} of {n}", text)
        self.assertIn("The questions were used during development. An AI assistant proposed the grades and the team checked them.",
                      [c.value for c in tab.caption])
        table_html = " ".join(x.proto.body for x in tab.expander[0].get("html"))
        self.assertIn(f"<td>{before['fully_correct']} ({round(100 * before['fully_correct'] / n)}%)</td>", table_html)
        self.assertIn(f"<td>{after['fully_correct']} ({round(100 * after['fully_correct'] / n)}%)</td>", table_html)
        self.assertIn("results/heldout/summary.json", [c.value for c in tab.expander[0].caption])
        items = summary["items"]
        tuning = next(t for t in app.tabs if t.label == "Fine-tuning")
        line = (f"On 36 clauses from unused tenders (same method): base {items['base']['core_f1']:.1%}, "
                f"fine-tuned {items['fine_tuned']['core_f1']:.1%}, two-step {items['two_step_enforced']['core_f1']:.1%} "
                "Core F1.")
        self.assertIn(line, " ".join(m.value for m in tuning.markdown))
        self.assertIn("base 15.8%, fine-tuned 81.2%, two-step 77.1% Core F1.", line)

    def test_missing_results_file_shows_info_without_exception(self):
        from app import results_page
        original_root = results_page.ROOT
        with tempfile.TemporaryDirectory() as temporary:
            results_page.ROOT = pathlib.Path(temporary)
            try:
                with patch.object(results_page.st, "info") as info:
                    results_page._load("missing.json", "Missing data")
                    info.assert_called_once_with("Missing data is unavailable: FileNotFoundError.")
            finally:
                results_page.ROOT = original_root


if __name__ == "__main__":
    unittest.main()


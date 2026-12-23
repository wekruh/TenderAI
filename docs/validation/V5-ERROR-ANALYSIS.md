# V5 real development error analysis

CPU-only review of the 22 V5 predictions in
`%LOCALAPPDATA%/TenderAI-v5/real-eval/predictions.jsonl` against
`data/finetune/test_real.jsonl`. No references were changed. This is
development evidence and cannot establish independent generalization.
The source audit matched 19/22 excerpts to pinned PDF pages by strict
normalized substring. The other three involve documented PDF text formatting.
The review below compares the recorded excerpts and outputs. It does not
independently certify the legal interpretation or completeness of a tender.

## Results

Recomputed with `finetune.metrics.score_one` and `aggregate` on rows with
`model == "v5"`. JSON valid 22/22, schema valid 17/22, exact 6/22.
Core precision 56.52%, recall 61.90%, F1 59.09%. Field F1 72.73%.
Error tags overlap. Reference agreement failures comprise exact 16,
logic 8, missing core 6, extra core 6, scope 6, schema 5,
qualifier mismatch 5, null correctness 5, type 5, mandatory 3.
The metric parser may accept a leading JSON object with trailing text.
Inspect raw outputs before treating JSON validity as strict single-object output.

## Case review

| Case | Observation |
|---|---|
| euspa_t5 | Drops the compliant alternative from the OR; equivalent flag retained. |
| euspa_t6 | Uses equality and drops software-development domain. Source says exactly two, so equality is defensible. Reference uses greater-than-or-equal. Review the reference operator before interpreting the score. |
| hpc_t1 | Exact reference agreement. Scope/complexity and deadline details are not fully represented in the reference. |
| eurofound_b2 | Exact reference agreement. Reference uses data analytics for source data pipelines. Potential domain mapping ambiguity. |
| ec_f1 | Exact reference agreement on EUR 12 million and two-year average. |
| hpc_p1 | Adds unsupported ten-year window and domain; schema invalid. Geographic qualification in source is not represented in reference. |
| hpc_p2 | Changes one frontend and one backend to two each, omits experience condition, and emits an additional JSON object. Reference captures conjunction and five years. |
| hpc_p3 | Adds unsupported domain, six-year window and country; drops role on experience. Country key is outside schema. |
| hpc_team | Exact reference agreement on minimum five staff. Subsequent role list is outside excerpt. |
| hpc_eu_team | Changes scope and invents structured location conditions relative to null reference. Source does contain a location condition. Reference may be incomplete. |
| hpc_sv1 | Wrong type and scope, unsupported fields and malformed numeric value. Main and backup cloud zones are in source, but reference encodes EU data protection only. Review schema coverage and reference. |
| hpc_sv6 | Exact reference agreement on GDPR. |
| eacea_senior | Uses senior instead of senior_profile. Text has an exception that reference does not encode. PDF extraction has a spacing mismatch. |
| eacea_training | Treats recommendation as mandatory and adds staff training field outside schema. Reference has optional/null. |
| ec_parf | Predicts award criterion and null, missing the three-to-five range. Reference interprets PARFs as similar projects. Source excerpt alone does not establish that interpretation. |
| ec_guarantee | Correct twelve-month minimum, wrong scope (contract versus product). |
| ec_patch | Omits mandatory 30-day delivery and returns unclear/null. Reference omits the immediate-action exception for emerging threats. |
| ec_lang_b2 | Correct B2 English, adds unsupported translator role. Page 162 identifies a user interface designer. PDF hyphen formatting mismatch. |
| ec_lang_c1 | Correct C1 English, adds unsupported translator role. Page 164 identifies a cloud expert. PDF hyphen formatting mismatch. |
| budg_ffc | Converts notification of foreign contributions into turnover threshold, using an unsupported field. Reference is other/null. |
| budg_ai | Exact reference agreement on other/null. Disclosure obligation is not represented as a checkable condition. |
| hpc_min_req | Predicts unknown/unclear for continuing minimum requirements. Reference marks contract/mandatory with null expression. |

## Reproduction

From the repository root, in PowerShell with UTF-8 enabled

```powershell
$env:PYTHONUTF8 = "1"
@'
import os, json, pathlib, collections
from scripts.compare_real_extraction import read_rows, error_tags
from finetune.metrics import score_one, aggregate
p = pathlib.Path(os.environ["LOCALAPPDATA"]) / "TenderAI-v5/real-eval/predictions.jsonl"
rows = [r for r in read_rows(p) if r["model"] == "v5"]
scores = [score_one(r["raw_output"], r["reference"]) for r in rows]
print(aggregate(scores))
print(collections.Counter(t for s in scores for t in error_tags(s)))
'@ | python -
```

Source checks can be repeated with
`python scripts/check_real_extraction_sources.py`. The three formatting
mismatches cause a nonzero exit. Suggested future work is independent review
of disputed references and a new procedure-held-out, human-reviewed test set.
Keep these development labels and scores unchanged for comparison.

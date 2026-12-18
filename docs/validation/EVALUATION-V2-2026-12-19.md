# Evaluation V2 sensitivity check

The 22 excerpts are development cases previously inspected by the project.
V1 references and predictions remain unchanged. V2 normalizes case, whitespace
and underscore separators in role and domain attributes only. It retains the
original schema, operators, values, qualifiers, logic and scoring rules.
This is a formatting sensitivity check. It cannot resolve semantic ambiguity.
The separate schema V2 work does not alter this historical comparison.

## Archived paired results

| Output | V1 exact | V2 exact | V1 atom F1 | V2 atom F1 | Core F1 |
|---|---:|---:|---:|---:|---:|
| V5 F | 7/22 | 7/22 | .4444 | .4444 | .7111 |
| V7-A F | 7/22 | 7/22 | .4286 | .4286 | .7143 |
| V8 F | 7/22 | 7/22 | .4091 | .4091 | .6818 |
| Blind Luna | 8/22 | 8/22 | .3902 | .5366 | .7805 |

Only the blind atom score changes. Role and domain display spellings account
for the difference. Exact scores remain unchanged for every case. The blind
output was frozen before scoring, but is one AI diagnostic and is not a
human-reviewed ceiling. The small reused set cannot establish generalization.

## Source check

The following review compares the archived excerpt and reference. It records
uncertainty without changing labels or using it to route predictions.

| Case | Observation |
|---|---|
| euspa_t5 | Certification, equivalent and compliance alternatives. The reference's second alternative and equivalence representation warrant review. |
| euspa_t6 | Exactly two projects, leading role, production and three years. Reference uses a minimum operator and omits production. |
| hpc_t1 | One similar operational project in three years. Scope and complexity similarity are not represented. |
| eurofound_b2 | Three years developing data pipelines. Reference domain says data analytics, which is broader and different. |
| ec_f1 | Average turnover, EUR 12 million, two years. Core threshold and period are explicit. |
| hpc_p1 | Project manager and five years of related EU/EFTA projects. Reference omits the geographic domain. |
| hpc_p2 | Frontend and backend counts and five years of related projects. Attribution of experience to both roles is unclear. |
| hpc_p3 | One web designer and three years of related projects. Reference assigns the experience to the designer; the excerpt does not explicitly do so. |
| hpc_team | Five staff minimum. The excerpt ends before the list of roles. |
| hpc_eu_team | At least one operational team in EU/EFTA. Existing schema lacks a team location qualifier; null is a conservative representation. |
| hpc_sv1 | Hosting in separate environments and EU cloud zones with failover. Reference captures only location; data protection classification is debatable. |
| hpc_sv6 | Explicit mandatory GDPR principles. Reference captures the broad condition. |
| eacea_senior | Seven years for senior profiles, with an explicit exception. Reference omits the exception. |
| eacea_training | Recommendation of ten training days annually. Optional status is explicit, while scope is debatable. |
| ec_parf | Three to five PARFs submitted. The reference interprets these as similar projects without support in the excerpt. |
| ec_guarantee | Twelve month minimum from acceptance, with a longer period permitted. Reference captures the minimum but omits the start event. |
| ec_patch | Thirty days with immediate action under emerging threats. Reference omits the exception. |
| ec_lang_b2 | English B2 is explicit. Staff attribution relies on context outside this excerpt. |
| ec_lang_c1 | English C1 is explicit. Staff attribution relies on context outside this excerpt. |
| budg_ffc | Disclosure threshold and time window are explicit. Null reference loses the checkable disclosure condition. |
| budg_ai | Disclosure of AI use is explicit. Reference null leaves the disclosure requirement unrepresented. |
| hpc_min_req | General duration statement with no standalone measurable criterion. Null is reasonable. |

These are technical observations, not adjudicated replacement labels. Several
conditions need richer schema support or additional source context. Revisions
require independent review before a new evaluation set is frozen.

## Reproduction

Run `python -m unittest discover -s tests -p test_metrics_v2.py -v`.
The scorer accepts archived prediction files through
`scripts/evaluate_metrics_v2.py`. It requires matching case IDs and references,
and optionally accepts the frozen blind output and its private ID mapping.
Keep the resulting per-case report local. No models are loaded.

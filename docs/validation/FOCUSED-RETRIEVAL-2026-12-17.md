# Page focused retrieval experiment

The page focused option combines the existing chunk ranking with page level
BM25 and boosts explicitly named criterion codes. It operates within the
existing procedure, lot and version filters. The model receives a window around
the most relevant passage when the page is long.

On the 19 source questions, the scoped hybrid and parent baseline without
reranking found a gold page in 13/19 top-five lists, with MRR@5 0.570. Page
focused retrieval found one in 14/19, with MRR@5 0.605. With the cross encoder,
page focused MRR@5 was 0.490. The application therefore enables page focus
and leaves reranking optional. Results are in
`results/local_grounding_check/focused_retrieval.json`.

Six additional diagnostic questions on the same corpus scored 6/6 for both
methods. They were drafted from existing source pages and have not received
independent human review. These small samples cannot establish general accuracy.
Some individual questions still regress or miss the correct page.

Reproduce with

```bash
./.venv/bin/python scripts/compare_focused_retrieval.py --rerank --output results/local_grounding_check/focused_retrieval.json
./.venv/bin/python scripts/compare_focused_retrieval.py --cases-file tests/fixtures/focused_probes.jsonl --output results/local_grounding_check/focused_probes.json
```

The condition focused prompt is available as an experimental option. The
default remains the original advanced prompt. Two completed local generations
with the experimental prompt (D07 and D10) failed to retrieve the gold page
and produced unsupported answers. The support check hid both answers.
The remaining generation and paired control were stopped under memory pressure.
The partial outputs are in `focused_generation.json` and
`focused_generation_remaining.json` in the results directory. No improvement in
answer quality has been established. No new model training was performed.

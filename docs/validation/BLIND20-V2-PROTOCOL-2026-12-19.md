# Blind 20 v2 protocol

Twenty English questions were authored from five already indexed PDF
procedures, four per procedure. The topics cover procurement administration,
contract terms, documentation, evaluation and financial submission. Prior demo
questions, the earlier 20-question set, the evaluation cases and focused probes
were checked for semantic overlap. These are development-authored questions,
not independently human-verified gold.

The questions and references are stored separately outside Git in
`%LOCALAPPDATA%/TenderAI-blind20-v2`. References record the PDF page, source
file hash and extracted page-text hash. Both files were frozen before inference.
The questions file SHA-256 is
`ca0c04ccf219458f2538cc6c1c1312aa21da4c37eab3f9f5c2bfffd9ef74b40a`.
The private reference file SHA-256 is
`2f2ca988314b8f9341cd9c4716b21c0da45c5f359bc33db6f5cccbbf08c5bf61`.

Only the questions and source-scope metadata go to the inference runner.
Keep references outside its input and do not change either file after freezing.
Hash the output before opening references for grading. Record correct, partial,
wrong and abstained answers separately, along with reference-page Hit@5 and
citation support. This set becomes development-exposed after grading. Any future
independent claim needs a new set and independent review.

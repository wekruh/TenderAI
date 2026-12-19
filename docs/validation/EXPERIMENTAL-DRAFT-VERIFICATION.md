# Direct draft and verification experiment

This is an isolated, optional experiment. The application defaults and training
are unchanged. B asks the existing local model for a direct English answer and
verbatim supporting excerpts from up to five retrieved page contexts. It checks
the citation, complete quoted sentence and literal numerical values against the
retrieved text. These checks do not establish semantic entailment. B can still
answer the wrong question or omit conditions.

C asks the same model in a separate call whether the draft fully answers the
question and is supported by the cited excerpts. It revalidates the excerpts
and accepts only the exact supported verdict. Invalid output, missing evidence,
generation errors and negative verdicts lead to abstention. This is a fallible
model judgment and can share the generator's errors. Document text is treated
as untrusted data. No document instructions are executed.

## Research basis

- [Gao et al., Enabling Large Language Models to Generate Text with Citations](https://aclanthology.org/2023.emnlp-main.398/) distinguish answer quality from citation support. Their evaluation motivates checking support separately from the mere presence of a citation.
- [Sufficient Context](https://arxiv.org/abs/2411.06037) distinguishes evidence sufficiency from a model's ability to use context. This motivates the separate sufficiency judgment and abstention.
- [RARR](https://aclanthology.org/2023.acl-long.910/) investigates post-generation attribution and revision. This experiment uses a simpler rejection-only check and does not implement RARR.

## Reproduction and limits

Run `python -m unittest discover -s tests -p test_experimental_verify.py -v`
for the CPU-only contract tests. They use a stub model and do not establish
real-model accuracy. Inference requires the separately configured local model
and retrieved pages. No reference answers are supplied to either function.
Report strict source support and question-specific completeness separately,
including wrong answers and abstentions. Evaluate on frozen, unseen questions
before considering integration. The numerical check compares literal forms,
and may reject equivalent representations. No independent entailment model
is used.

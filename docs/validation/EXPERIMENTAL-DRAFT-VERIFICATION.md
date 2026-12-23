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

## Frozen 110-question run, 2026-12-19

The monitored local run used the same retrieved contexts for B and C.
Both produced identical answers and abstention decisions on all 110 cases.
The source review found the following outcomes.

| Rubric | Complete | Partial | Wrong | Abstained |
| --- | ---: | ---: | ---: | ---: |
| Question scope | 17 | 0 | 1 | 92 |
| Full reference detail | 12 | 5 | 1 | 92 |

Of the 92 rejected drafts, 46 quotations were not found on the cited page,
38 did not contain complete source sentences, three were invalid JSON, three
had invalid structure, one had an invalid answer and one lacked question
anchors. C did not verify rejected drafts and accepted all 18 valid B drafts.
One wrong answer therefore survived verification. The result mainly measures
the strict quotation format and direct drafting, with a same-model vote on
the accepted subset. It does not establish independent semantic verification.

The local B and C output hashes are respectively
`41d9eb83f460bc9e3f112aef49f893f2a757b0c424487e1328c2d8e79e4c2c2a` and
`49fd75272409e2bb8f07f8b0297f8a4d7ce6c8831400c16faf86e2989928a6ca`.
Outputs and source keys remain local under `TenderAI-abcd-110` and the
previously recorded source-audit directories. These are source comparisons,
not independent human approval.

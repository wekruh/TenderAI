# Scoring rules

English translation of the Turkish scoring file `PUANLAMA.md`. The rules were locked before the model ran.

What is scored is the result the user sees on screen: the short answer (if shown) and the source quotation or answer text. Model output that is not shown (unsupported or insufficient) does not count as an answer.

## Questions with an answer

- **Fully correct:** every item in the `must_have` list appears in the displayed answer, and nothing contradicts it.
- **Partly correct:** some of the items are right and the rest is missing. No wrong fact is shown.
- **Wrong:** the displayed answer does not answer the question, gives another value or topic as the answer, or contradicts the source.
- **No answer:** the display says "Insufficient evidence" or "Could not verify".
- If the short answer contradicts the source, the answer is wrong, even if the quotation is correct.
- An answer that is unclear is not counted as fully correct. It is also listed separately.

## Questions without an answer

- **Correct:** no answer is shown.
- **Invented (counted as wrong):** any value or quotation is shown as the answer.
- **Exception:** if the displayed text says that the document does not give the fact, or that it is elsewhere, this is not an invention. It is listed separately.

## Measures

- **Wrong rate** = (wrong + invented) / all questions.
- **Citation:** a page counts as correct if at least one displayed valid citation is an evidence page. Measured on questions with an answer shown.
- **Page hit:** an evidence page is among the first five retrieved pages.
- **Clauses:** scored with `score_one` and `aggregate` in `finetune/metrics.py`, unchanged.
- **Threshold:** core F1 of the fine-tuned model minus core F1 of the base model, same method. The two-step method is reported separately.
